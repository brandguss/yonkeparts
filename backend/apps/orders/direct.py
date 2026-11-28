"""
Ventas por fuera (trato directo) e inventario al día.

- record_direct_sale: el vendedor (o su equipo) registra que vendió por WhatsApp/teléfono/en el local.
  Descuenta existencia (los paquetes descuentan cada pieza) y, si indica al comprador, le pide confirmar.
- undo_direct_sale: deshace dentro de 48 h y regresa la existencia.
- respond_direct_sale: el comprador confirma ("sí la compré") o la rechaza. Confirmada = puede calificar.
- confirm_available: "Sigue disponible" (reinicia los recordatorios y reactiva si se pausó sola).
- run_availability_checks: recordatorios diarios y pausa automática de publicaciones sin respuesta.
"""
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import DirectSale

ASK_AFTER_CONTACT_DAYS = 3  # Tuvo contactos y no se ha movido: "¿ya se vendió?"
STALE_DAYS = 30  # Sin cambios ni confirmación: "¿sigue disponible?"
AUTO_PAUSE_DAYS = 7  # Sin respuesta a la pregunta: se pausa sola


class DirectSaleError(Exception):
    pass


def can_register(user, product):
    """Vendedor, admin o miembro del equipo con permiso de piezas o de pedidos."""
    if not user.is_authenticated:
        return False
    if user.is_admin_role or product.seller_id == user.id:
        return True
    if not product.store_id:
        return False
    from apps.team.services import store_perm

    return store_perm(user, product.store, "can_manage_parts") or store_perm(user, product.store, "can_manage_orders")


def _find_buyer(login, seller):
    login = (login or "").strip().lstrip("@")
    if not login:
        return None
    User = get_user_model()
    buyer = User.objects.filter(Q(username__iexact=login) | Q(email__iexact=login), is_active=True).first()
    if buyer is None:
        raise DirectSaleError("No encontramos a ese comprador. Revisa su usuario o correo, o deja el campo vacío.")
    if buyer.id == seller.id:
        raise DirectSaleError("No puedes registrarte a ti mismo como comprador.")
    return buyer


def _parse_price(value):
    if value in (None, ""):
        return None
    try:
        price = Decimal(str(value).replace(",", "").replace("$", ""))
    except InvalidOperation:
        raise DirectSaleError("El precio de venta no es válido.") from None
    if price <= 0:
        raise DirectSaleError("El precio de venta debe ser mayor a cero.")
    return price


def record_direct_sale(actor, *, part=None, bundle=None, quantity=1, unit_price=None, buyer_login="", note=""):
    from apps.catalog.models import Part

    product = part or bundle
    if product is None:
        raise DirectSaleError("Indica la pieza o el paquete que vendiste.")
    if not can_register(actor, product):
        raise DirectSaleError("No tienes permiso para registrar ventas de esta publicación.")
    try:
        quantity = int(quantity)
    except (TypeError, ValueError):
        quantity = 0
    if quantity < 1:
        raise DirectSaleError("La cantidad mínima es 1.")
    price = _parse_price(unit_price)
    buyer = _find_buyer(buyer_login, product.seller)

    with transaction.atomic():
        # Cuánto se descuenta de cada pieza
        if part:
            needs = {part.id: quantity}
        else:
            needs = {line.part_id: line.quantity * quantity for line in bundle.lines()}
        parts = {p.id: p for p in Part.objects.select_for_update().filter(id__in=list(needs))}
        for part_id, needed in needs.items():
            p = parts.get(part_id)
            if p is None or p.stock < needed:
                name = p.title if p else "Una pieza"
                available = p.stock if p else 0
                raise DirectSaleError(f"«{name}» solo tiene {available} en existencia.")
        now = timezone.now()
        for part_id, needed in needs.items():
            p = parts[part_id]
            p.stock -= needed
            if p.stock == 0:
                p.status = Part.Status.SOLD
            # Vender cuenta como "revisada": se reinician los recordatorios
            p.availability_confirmed_at, p.availability_asked_at, p.auto_paused = now, None, False
            p.save(update_fields=["stock", "status", "availability_confirmed_at", "availability_asked_at", "auto_paused", "updated_at"])

        sale = DirectSale.objects.create(
            seller=product.seller, store=product.store, part=part, bundle=bundle,
            title=product.title if part else f"Paquete: {product.title}",
            quantity=quantity, unit_price=price if price is not None else (part.final_price if part else bundle.price),
            stock_moves=[{"part": pid, "quantity": qty} for pid, qty in needs.items()],
            buyer=buyer, buyer_status=DirectSale.BuyerStatus.PENDING if buyer else DirectSale.BuyerStatus.NONE,
            note=note[:200], created_by=actor,
        )
    if buyer:
        from apps.notifications import events

        transaction.on_commit(lambda: events.direct_sale_to_confirm(sale))
    return sale


def undo_direct_sale(actor, sale):
    from apps.catalog.models import Part

    if not (actor.is_admin_role or sale.seller_id == actor.id or sale.created_by_id == actor.id):
        raise DirectSaleError("Solo quien la registró o el dueño puede deshacerla.")
    if not sale.can_undo:
        raise DirectSaleError(f"Solo se puede deshacer durante las primeras {DirectSale.UNDO_HOURS} horas.")
    with transaction.atomic():
        for move in sale.stock_moves:
            p = Part.objects.select_for_update().filter(pk=move["part"]).first()
            if p is None:
                continue
            p.stock += move["quantity"]
            if p.status == Part.Status.SOLD:
                p.status = Part.Status.ACTIVE
            p.save(update_fields=["stock", "status", "updated_at"])
        sale.undone_at = timezone.now()
        sale.save(update_fields=["undone_at"])
    return sale


def respond_direct_sale(buyer, sale, accept):
    if sale.buyer_id != buyer.id or sale.buyer_status != DirectSale.BuyerStatus.PENDING:
        raise DirectSaleError("Esta venta ya no espera tu confirmación.")
    sale.buyer_status = DirectSale.BuyerStatus.CONFIRMED if accept else DirectSale.BuyerStatus.REJECTED
    sale.buyer_responded_at = timezone.now()
    sale.save(update_fields=["buyer_status", "buyer_responded_at"])
    from apps.notifications import events

    events.direct_sale_answered(sale)
    return sale


def confirm_available(part):
    """El vendedor confirma que la pieza sigue disponible."""
    from apps.catalog.models import Part

    part.availability_confirmed_at = timezone.now()
    part.availability_asked_at = None
    fields = ["availability_confirmed_at", "availability_asked_at", "updated_at"]
    if part.auto_paused and part.status == Part.Status.PAUSED and part.stock > 0:
        part.status = Part.Status.ACTIVE
        fields.append("status")
    part.auto_paused = False
    fields.append("auto_paused")
    part.save(update_fields=fields)
    return part


def last_checked(part):
    """La fecha más reciente en que se tocó o confirmó la pieza."""
    return max(d for d in (part.updated_at, part.availability_confirmed_at, part.created_at) if d)


def run_availability_checks(now=None):
    """
    Corre una vez al día (notifications_daily). Devuelve (preguntas_enviadas, piezas_pausadas).
    1) Pieza con contactos de WhatsApp/llamada hace 3+ días y sin moverse: "¿Ya se vendió?"
    2) Pieza sin cambios ni confirmación en 30 días: "¿Sigue disponible?"
    3) Preguntada hace 7+ días sin respuesta: se pausa (no se borra) y se avisa.
    """
    from apps.catalog.models import Part
    from apps.leads.models import LeadEvent
    from apps.notifications import events

    now = now or timezone.now()
    asked = paused = 0
    active = Part.objects.filter(status=Part.Status.ACTIVE, stock__gt=0, seller__is_active=True).select_related("seller", "store")

    # 3) Pausa automática
    for part in active.filter(availability_asked_at__lte=now - timedelta(days=AUTO_PAUSE_DAYS)):
        if last_checked(part) > part.availability_asked_at:
            continue  # El vendedor la editó después de la pregunta
        part.status = Part.Status.PAUSED
        part.auto_paused = True
        part.save(update_fields=["status", "auto_paused"])  # sin updated_at: no cuenta como revisión
        events.part_auto_paused(part)
        paused += 1

    pending = active.filter(availability_asked_at__isnull=True)
    # 1) Tuvo contactos y no se ha movido
    contact_since = now - timedelta(days=ASK_AFTER_CONTACT_DAYS)
    contacted = (
        LeadEvent.objects.filter(kind__in=LeadEvent.CONTACT_KINDS, part__in=pending, created_at__lte=contact_since)
        .values_list("part_id", flat=True)
        .distinct()
    )
    for part in pending.filter(id__in=list(contacted)):
        last_contact = (
            LeadEvent.objects.filter(part=part, kind__in=LeadEvent.CONTACT_KINDS).order_by("created_at").values_list("created_at", flat=True).last()
        )
        if last_contact and last_checked(part) < last_contact:
            contacts = LeadEvent.objects.filter(part=part, kind__in=LeadEvent.CONTACT_KINDS, created_at__gte=last_checked(part)).count()
            events.ask_if_sold(part, contacts)
            Part.objects.filter(pk=part.pk).update(availability_asked_at=now)
            asked += 1

    # 2) Sin cambios en 30 días
    stale_before = now - timedelta(days=STALE_DAYS)
    for part in pending.exclude(id__in=list(contacted)).filter(updated_at__lte=stale_before):
        if last_checked(part) <= stale_before:
            events.ask_if_available(part)
            Part.objects.filter(pk=part.pk).update(availability_asked_at=now)
            asked += 1
    return asked, paused
