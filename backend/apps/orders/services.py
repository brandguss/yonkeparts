"""Lógica de negocio de checkout, pago y avance de pedidos."""
import secrets
import uuid
from collections import defaultdict
from decimal import Decimal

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
def create_checkout(user):
    """
    Convierte el carrito en pedidos (uno por vendedor/tienda) y un Payment pendiente.
    Devuelve el Payment creado.
    """
    items = list(
        CartItem.objects.filter(user=user).select_related(
            "part", "part__store", "part__seller", "part__address"
        ).prefetch_related("part__images")
    )
    if not items:
        raise OrderError("Tu carrito está vacío.")

    errors = []
    for item in items:
        part = item.part
        if part.seller_id == user.id:
            errors.append(f"«{part.title}» es tuya; no puedes comprar tus propias piezas.")
        elif not part.is_purchasable:
            errors.append(f"«{part.title}» ya no está disponible.")
        elif item.quantity > part.stock:
            errors.append(f"«{part.title}» solo tiene {part.stock} disponible(s).")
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
            groups[(item.part.seller_id, item.part.store_id)].append(item)

        grand_total = Decimal("0")
        for (seller_id, store_id), group in groups.items():
            first_part = group[0].part
            order = Order.objects.create(
                code=_new_code(),
                checkout_id=checkout_id,
                buyer=user,
                seller_id=seller_id,
                store_id=store_id,
                pickup_address=first_part.address.full_text if first_part.address else "",
            )
            subtotal = discount = Decimal("0")
            for item in group:
                part = item.part
                offer = part.best_offer
                final = part.final_price
                image = part.main_image
                OrderItem.objects.create(
                    order=order,
                    part=part,
                    title=part.title,
                    image_path=image.image.name if image else "",
                    unit_price=part.price,
                    discount_percent=offer.discount_percent if offer else 0,
                    final_unit_price=final,
                    quantity=item.quantity,
                    line_total=final * item.quantity,
                )
                subtotal += part.price * item.quantity
                discount += (part.price - final) * item.quantity
            order.subtotal = subtotal
            order.discount_total = discount
            order.total = subtotal - discount
            order.save(update_fields=["subtotal", "discount_total", "total"])
            _event(order, Order.Status.PENDING, user, "Pedido creado, esperando pago.")
            grand_total += order.total

        return Payment.objects.create(checkout_id=checkout_id, buyer=user, amount=grand_total)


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
        parts = {p.id: p for p in Part.objects.select_for_update().filter(id__in=[i.part_id for i in items])}

        payment.attempts += 1
        payment.card_brand = card_brand[:20]
        payment.card_last4 = card_last4[-4:]
        payment.holder_name = holder_name[:120]

        # 1) Stock
        for item in items:
            part = parts.get(item.part_id)
            if part is None or part.status != Part.Status.ACTIVE or part.stock < item.quantity:
                payment.status = Payment.Status.DECLINED
                payment.failure_reason = f"«{item.title}» se agotó antes de pagar. No se realizó ningún cargo."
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
        for item in items:
            part = parts[item.part_id]
            part.stock -= item.quantity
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


def can_manage(order, user):
    return user.is_authenticated and (order.seller_id == user.id or user.is_admin_role)


def allowed_actions(order, user):
    """Acciones disponibles para quien consulta el pedido (las usa el frontend)."""
    actions = []
    if can_manage(order, user):
        if order.status in NEXT_STATUS:
            actions.append("advance")
        if order.status == Order.Status.READY:
            actions.append("confirm_pickup")
        if order.status in (Order.Status.PAID, Order.Status.PREPARING, Order.Status.READY):
            actions.append("cancel")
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
    order.save(update_fields=["status", date_field, "updated_at"])
    _event(order, new_status, user, note)
    from apps.notifications import events

    events.order_advanced(order)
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

    events.order_delivered(order)
    return order


def confirm_pickup_by_code(user, code):
    """El vendedor escribe solo el código de 6 dígitos que le dicta el comprador."""
    code = "".join(c for c in (code or "") if c.isdigit())
    if len(code) != 6:
        raise OrderError("El código de entrega tiene 6 dígitos.")
    qs = Order.objects.filter(status=Order.Status.READY, pickup_code=code)
    if not user.is_admin_role:
        qs = qs.filter(seller=user)
    order = qs.first()
    if order is None:
        raise OrderError("No hay un pedido listo para recoger con ese código.")
    return confirm_pickup(order, user, code=code)


def cancel_order(order, user, reason=""):
    if "cancel" not in allowed_actions(order, user):
        raise OrderError("Este pedido ya no se puede cancelar.")
    with transaction.atomic():
        was_paid = order.status in Order.PAID_STATUSES
        if was_paid:
            # Regresa el stock
            for item in order.items.select_related("part"):
                if item.part:
                    part = Part.objects.select_for_update().get(pk=item.part_id)
                    part.stock += item.quantity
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
