"""Lógica de negocio de checkout, pago y avance de pedidos."""
import secrets
import uuid
from collections import defaultdict
from decimal import Decimal

from django.conf import settings

from django.db import transaction
from django.utils import timezone

from apps.catalog.models import Part
from apps.common.utils import random_code

from .gateway import get_gateway
from .models import CartItem, Order, OrderEvent, OrderItem, Payment


OPEN_STATUSES = ["pagado", "alistando", "lista"]


class OrderError(Exception):
    """Error de negocio con mensaje para el usuario."""

    def __init__(self, message):
        self.message = message if isinstance(message, list) else [message]
        super().__init__("; ".join(self.message))


def _new_code():
    while True:
        code = random_code(8, prefix="YP-")
        if not Order.objects.filter(code=code).exists():
            return code


def _new_pickup_code(seller_id):
    """Código de 6 dígitos, único entre los pedidos abiertos del mismo vendedor."""
    open_codes = set(
        Order.objects.filter(seller_id=seller_id, status__in=OPEN_STATUSES).values_list("pickup_code", flat=True)
    )
    while True:
        code = f"{secrets.randbelow(10**6):06d}"
        if code not in open_codes:
            return code


def _event(order, status, user=None, note=""):
    OrderEvent.objects.create(order=order, status=status, created_by=user, note=note)


# ---------------------------------------------------------------------------
# Checkout
# ---------------------------------------------------------------------------
def protected_fee(amount):
    """Tarifa de Pago protegido para el comprador: porcentaje con mínimo (settings.YP)."""
    from decimal import ROUND_HALF_UP

    amount = Decimal(amount or 0)
    if amount <= 0:
        return Decimal("0.00")
    pct = Decimal(str(settings.YP["PROTECTED_FEE_PERCENT"])) / 100
    minimum = Decimal(str(settings.YP["PROTECTED_FEE_MIN"]))
    return max(amount * pct, minimum).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def stock_needs(items):
    """Existencia que necesita cada pieza para surtir los artículos (los paquetes se desglosan)."""
    needs = defaultdict(int)
    for item in items:
        if item.components:
            for comp in item.components:
                needs[comp["part"]] += comp["quantity"] * item.quantity
        elif item.part_id:
            needs[item.part_id] += item.quantity
    return needs


def create_checkout(user):
    """
    Convierte el carrito en pedidos (uno por vendedor/tienda) y un Payment pendiente.
    El carrito puede tener piezas sueltas y paquetes. Devuelve el Payment creado.
    """
    items = list(
        CartItem.objects.filter(user=user).select_related(
            "part", "part__store", "part__seller", "part__address",
            "bundle", "bundle__store", "bundle__seller",
        ).prefetch_related("part__images", "bundle__items__part__images", "bundle__items__part__address")
    )
    if not items:
        raise OrderError("Tu carrito está vacío.")

    errors = []
    for item in items:
        if item.part_id:
            part = item.part
            if part.seller_id == user.id:
                errors.append(f"«{part.title}» es tuya; no puedes comprar tus propias piezas.")
            elif not part.is_available:
                errors.append(f"«{part.title}» ya no está disponible.")
            elif not part.online_payment:
                errors.append(f"«{part.title}»: el vendedor ya no acepta Pago protegido. Contáctalo directamente.")
            elif item.quantity > part.stock:
                errors.append(f"«{part.title}» solo tiene {part.stock} disponible(s).")
        else:
            bundle = item.bundle
            available = bundle.available_quantity
            if bundle.seller_id == user.id:
                errors.append(f"El paquete «{bundle.title}» es tuyo.")
            elif not available:
                errors.append(f"El paquete «{bundle.title}» ya no está disponible.")
            elif not bundle.online_payment:
                errors.append(f"El paquete «{bundle.title}»: el vendedor ya no acepta Pago protegido.")
            elif item.quantity > available:
                errors.append(f"Del paquete «{bundle.title}» solo hay {available} disponible(s).")
    if errors:
        raise OrderError(errors)

    with transaction.atomic():
        # Cancela checkouts anteriores que el usuario dejó sin pagar
        stale = Order.objects.filter(buyer=user, status=Order.Status.PENDING)
        Payment.objects.filter(checkout_id__in=stale.values("checkout_id"), status__in=["pendiente", "rechazado"]).delete()
        stale.update(status=Order.Status.CANCELLED, cancelled_at=timezone.now(), cancel_reason="Checkout reemplazado")

        checkout_id = uuid.uuid4()
        groups = defaultdict(list)
        for item in items:
            product = item.product
            groups[(product.seller_id, product.store_id)].append(item)

        grand_total = Decimal("0")
        for (seller_id, store_id), group in groups.items():
            first = group[0]
            if first.part_id:
                address = first.part.address
            else:
                first_line = first.bundle.lines()[0]
                address = first_line.part.address
            order = Order.objects.create(
                code=_new_code(),
                checkout_id=checkout_id,
                buyer=user,
                seller_id=seller_id,
                store_id=store_id,
                pickup_address=address.full_text if address else "",
            )
            subtotal = discount = Decimal("0")
            for item in group:
                if item.part_id:
                    part = item.part
                    offer = part.best_offer
                    final = part.final_price
                    image = part.main_image
                    OrderItem.objects.create(
                        order=order, part=part, title=part.title,
                        image_path=image.image.name if image else "",
                        unit_price=part.price,
                        discount_percent=offer.discount_percent if offer else 0,
                        final_unit_price=final, quantity=item.quantity, line_total=final * item.quantity,
                    )
                    subtotal += part.price * item.quantity
                    discount += (part.price - final) * item.quantity
                else:
                    bundle = item.bundle
                    image = bundle.main_image
                    components = [
                        {"part": line.part_id, "quantity": line.quantity, "title": line.part.title} for line in bundle.lines()
                    ]
                    OrderItem.objects.create(
                        order=order, bundle=bundle, components=components, title=f"Paquete: {bundle.title}",
                        image_path=image.image.name if image else "",
                        unit_price=bundle.price, final_unit_price=bundle.price,
                        quantity=item.quantity, line_total=bundle.price * item.quantity,
                    )
                    subtotal += bundle.price * item.quantity
            order.subtotal = subtotal
            order.discount_total = discount
            order.total = subtotal - discount
            order.save(update_fields=["subtotal", "discount_total", "total"])
            _event(order, Order.Status.PENDING, user, "Pedido creado, esperando pago.")
            grand_total += order.total

        fee = protected_fee(grand_total)
        return Payment.objects.create(checkout_id=checkout_id, buyer=user, amount=grand_total + fee, fee_total=fee)


def process_payment(user, checkout_id, token, card_brand="", card_last4="", holder_name=""):
    """
    Cobra el checkout con la pasarela configurada.
    1) Bloquea las piezas y verifica stock  2) Cobra  3) Descuenta stock y marca pagado.
    """
    with transaction.atomic():
        try:
            payment = Payment.objects.select_for_update().get(checkout_id=checkout_id, buyer=user)
        except Payment.DoesNotExist:
            raise OrderError("No encontramos este pago.")
        if payment.status == Payment.Status.APPROVED:
            return payment  # Idempotente: doble clic en "Pagar" no cobra dos veces

        orders = list(
            Order.objects.filter(checkout_id=checkout_id, buyer=user, status=Order.Status.PENDING)
            .prefetch_related("items")
        )
        if not orders:
            raise OrderError("Este pedido ya no está disponible. Vuelve a generar tu compra.")

        items = [item for order in orders for item in order.items.all()]
        needs = stock_needs(items)
        parts = {p.id: p for p in Part.objects.select_for_update().filter(id__in=list(needs))}

        payment.attempts += 1
        payment.card_brand = card_brand[:20]
        payment.card_last4 = card_last4[-4:]
        payment.holder_name = holder_name[:120]

        # 1) Stock (las piezas de un paquete pueden estar pausadas como venta individual)
        for part_id, needed in needs.items():
            part = parts.get(part_id)
            if part is None or part.status not in (Part.Status.ACTIVE, Part.Status.PAUSED) or part.stock < needed:
                title = part.title if part else "Una pieza"
                payment.status = Payment.Status.DECLINED
                payment.failure_reason = f"«{title}» se agotó antes de pagar. No se realizó ningún cargo."
                payment.save()
                return payment

        # 2) Cobro
        result = get_gateway().charge(payment.amount, token, description=f"YonkeParts {checkout_id}")
        if not result.approved:
            payment.status = Payment.Status.DECLINED
            payment.failure_reason = result.message
            payment.save()
            return payment

        # 3) Confirmación
        now = timezone.now()
        for part_id, needed in needs.items():
            part = parts[part_id]
            part.stock -= needed
            if part.stock == 0:
                part.status = Part.Status.SOLD
            part.save(update_fields=["stock", "status", "updated_at"])

        from apps.billing.services import commission_for

        for order in orders:
            order.status = Order.Status.PAID
            order.paid_at = now
            order.pickup_token = secrets.token_urlsafe(24)
            order.pickup_code = _new_pickup_code(order.seller_id)
            order.commission_percent, order.commission_amount = commission_for(order.seller, order.total)
            order.seller_payout = order.total - order.commission_amount
            order.save(
                update_fields=[
                    "status", "paid_at", "pickup_token", "pickup_code", "commission_percent",
                    "commission_amount", "seller_payout", "updated_at",
                ]
            )
            _event(order, Order.Status.PAID, user, "Pago aprobado. Tu ticket electrónico está listo.")

        payment.status = Payment.Status.APPROVED
        payment.provider = get_gateway().name
        payment.provider_reference = result.reference
        payment.failure_reason = ""
        payment.paid_at = now
        payment.save()

        CartItem.objects.filter(user=user, part_id__in=parts.keys()).delete()

        from apps.notifications import events

        events.payment_approved(payment, orders)
        return payment


# ---------------------------------------------------------------------------
# Avance del pedido (vendedor)
# ---------------------------------------------------------------------------
NEXT_STATUS = {
    Order.Status.PAID: (Order.Status.PREPARING, "preparing_at", "El vendedor está alistando tu pieza."),
    Order.Status.PREPARING: (
        Order.Status.READY,
        "ready_at",
        "Tu pieza está lista. Muestra tu código QR al recogerla.",
    ),
}


def _team_perm(order, user, perm):
    from apps.team.services import store_perm

    return bool(order.store_id and store_perm(user, order.store, perm))


def can_manage(order, user):
    """Dueño, admin o miembro activo del equipo de la tienda con permiso de atender pedidos."""
    if not user.is_authenticated:
        return False
    return order.seller_id == user.id or user.is_admin_role or _team_perm(order, user, "can_manage_orders")


def can_cancel(order, user):
    return order.seller_id == user.id or user.is_admin_role or _team_perm(order, user, "can_cancel_orders")


def can_assign_others(order, user):
    return order.seller_id == user.id or user.is_admin_role or _team_perm(order, user, "can_assign_orders")


def can_see_finances(order, user):
    return order.seller_id == user.id or user.is_admin_role or _team_perm(order, user, "can_view_finances")


def allowed_actions(order, user):
    """Acciones disponibles para quien consulta el pedido (las usa el frontend)."""
    actions = []
    if can_manage(order, user):
        if order.status in NEXT_STATUS:
            actions.append("advance")
        if order.status == Order.Status.READY:
            actions.append("confirm_pickup")
        if order.status in OPEN_STATUSES:
            if can_cancel(order, user):
                actions.append("cancel")
            if order.assigned_to_id != user.id:
                actions.append("assign_self")
            if can_assign_others(order, user):
                actions.append("assign")
    if order.buyer_id == user.id:
        if order.status == Order.Status.PENDING:
            actions.append("pay")
        if order.status in (Order.Status.PENDING, Order.Status.PAID) and "cancel" not in actions:
            actions.append("cancel")
    return actions


def advance_order(order, user):
    if not can_manage(order, user):
        raise OrderError("No puedes modificar este pedido.")
    if order.status not in NEXT_STATUS:
        raise OrderError("Este pedido no se puede avanzar desde su estado actual.")
    new_status, date_field, note = NEXT_STATUS[order.status]
    order.status = new_status
    setattr(order, date_field, timezone.now())
    fields = ["status", date_field, "updated_at"]
    if order.assigned_to_id is None:
        # Quien empieza a atender un pedido sin asignar se lo queda
        order.assigned_to, order.assigned_at = user, timezone.now()
        fields += ["assigned_to", "assigned_at"]
    order.save(update_fields=fields)
    _event(order, new_status, user, note)
    from apps.notifications import events

    events.order_advanced(order, actor=user)
    return order


def confirm_pickup(order, user, token="", code=""):
    """Confirma la entrega con el token del QR o con el código de 6 dígitos."""
    from django.conf import settings

    if not can_manage(order, user):
        raise OrderError("Solo el vendedor puede confirmar la entrega.")
    if order.status != Order.Status.READY:
        raise OrderError("El pedido todavía no está marcado como listo.")
    max_attempts = settings.YP["MAX_PICKUP_ATTEMPTS"]
    if order.failed_pickup_attempts >= max_attempts:
        raise OrderError("Demasiados intentos con código incorrecto. Contacta a soporte para liberar la entrega.")
    code = "".join(c for c in (code or "") if c.isdigit())
    valid = (token and secrets.compare_digest(token, order.pickup_token)) or (
        code and order.pickup_code and secrets.compare_digest(code, order.pickup_code)
    )
    if not valid:
        order.failed_pickup_attempts += 1
        order.save(update_fields=["failed_pickup_attempts"])
        left = max_attempts - order.failed_pickup_attempts
        raise OrderError(f"El código no corresponde a este pedido. Te quedan {left} intento(s).")
    order.status = Order.Status.DELIVERED
    order.delivered_at = timezone.now()
    order.save(update_fields=["status", "delivered_at", "updated_at"])
    _event(order, Order.Status.DELIVERED, user, "Pieza entregada al comprador. ¡Gracias por tu compra!")
    from apps.notifications import events

    events.order_delivered(order, actor=user)
    return order


def confirm_pickup_by_code(user, code):
    """El vendedor escribe solo el código de 6 dígitos que le dicta el comprador."""
    code = "".join(c for c in (code or "") if c.isdigit())
    if len(code) != 6:
        raise OrderError("El código de entrega tiene 6 dígitos.")
    qs = Order.objects.filter(status=Order.Status.READY, pickup_code=code)
    if not user.is_admin_role:
        from django.db.models import Q

        from apps.team.services import stores_with_perm

        # Mis ventas o las de tiendas donde atiendo pedidos
        qs = qs.filter(Q(seller=user) | Q(store__in=stores_with_perm(user, "can_manage_orders")))
    matches = list(qs[:2])
    if not matches:
        raise OrderError("No hay un pedido listo para recoger con ese código.")
    if len(matches) > 1:
        raise OrderError("Ese código coincide con pedidos de varias tiendas. Escanea el QR del comprador.")
    order = matches[0]
    return confirm_pickup(order, user, code=code)


def assign_order(order, actor, assignee):
    """Asigna (o quita con assignee=None) el pedido a alguien del equipo."""
    from apps.team.services import order_assignees

    if order.status not in OPEN_STATUSES:
        raise OrderError("Solo se pueden asignar pedidos pagados que no se han entregado.")
    if assignee is not None and assignee.id == actor.id:
        if not can_manage(order, actor):
            raise OrderError("No puedes tomar este pedido.")
    elif not can_assign_others(order, actor):
        raise OrderError("No tienes permiso para asignar pedidos a otras personas.")
    if assignee is not None and not order_assignees(order).filter(pk=assignee.pk).exists():
        raise OrderError("Esa persona no puede atender pedidos de esta tienda.")
    order.assigned_to = assignee
    order.assigned_at = timezone.now() if assignee else None
    order.save(update_fields=["assigned_to", "assigned_at", "updated_at"])
    note = f"Asignado a {assignee.username}." if assignee else "Pedido sin asignar."
    _event(order, order.status, actor, note)
    if assignee and assignee.id != actor.id:
        from apps.notifications import events

        events.order_assigned(order, actor)
    return order


def cancel_order(order, user, reason=""):
    if "cancel" not in allowed_actions(order, user):
        raise OrderError("Este pedido ya no se puede cancelar.")
    with transaction.atomic():
        was_paid = order.status in Order.PAID_STATUSES
        if was_paid:
            # Regresa el stock (también el de las piezas de los paquetes)
            for part_id, qty in stock_needs(list(order.items.all())).items():
                part = Part.objects.select_for_update().filter(pk=part_id).first()
                if part is None:
                    continue
                part.stock += qty
                if part.status == Part.Status.SOLD:
                    part.status = Part.Status.ACTIVE
                part.save(update_fields=["stock", "status", "updated_at"])
            payment = Payment.objects.filter(checkout_id=order.checkout_id).first()
            if payment and payment.provider_reference:
                get_gateway().refund(payment.provider_reference, order.total)
        order.status = Order.Status.CANCELLED
        order.cancelled_at = timezone.now()
        order.cancel_reason = reason[:200]
        order.save(update_fields=["status", "cancelled_at", "cancel_reason", "updated_at"])
        note = "Pedido cancelado." + (" Reembolso simulado enviado." if was_paid else "")
        _event(order, Order.Status.CANCELLED, user, f"{note} {reason}".strip())
        from apps.notifications import events

        events.order_cancelled(order, user)
    return order
