"""Reglas de planes: qué plan tiene un usuario, límites, comisión y destacados."""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.orders.gateway import get_gateway

from .models import Boost, Charge, Plan, Subscription


def staff_seats_used(user):
    from apps.team.services import staff_seats_used as seats

    return seats(user)


class BillingError(Exception):
    def __init__(self, message):
        self.message = message
        super().__init__(message)


def free_plan():
    return Plan.objects.get(code="gratis")


def get_plan(user):
    """Plan vigente del usuario; si no tiene suscripción vigente, el plan Gratis."""
    try:
        sub = user.subscription
    except (Subscription.DoesNotExist, AttributeError):
        sub = None
    if sub and sub.is_current:
        return sub.plan
    return free_plan()


def month_start():
    now = timezone.localtime()
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def usage(user):
    """Uso actual contra los límites del plan."""
    from apps.catalog.models import Part

    plan = get_plan(user)
    used_boosts = Boost.objects.filter(user=user, source=Boost.Source.PLAN, created_at__gte=month_start()).count()
    return {
        "active_parts": Part.objects.filter(seller=user, status=Part.Status.ACTIVE).count(),
        "max_active_parts": plan.max_active_parts,
        "stores": user.stores.filter(is_active=True).count(),
        "max_stores": plan.max_stores,
        "boosts_used": used_boosts,
        "boosts_included": plan.monthly_boosts,
        "boosts_left": max(plan.monthly_boosts - used_boosts, 0),
        "vehicle_listings": user.vehicle_listings.filter(status="activa").count(),
        "max_vehicle_listings": plan.max_vehicle_listings,
        "staff": staff_seats_used(user),
        "max_staff": plan.max_staff,
    }


def can_add_active_part(user):
    if user.is_admin_role:
        return True
    plan = get_plan(user)
    if plan.max_active_parts is None:
        return True
    from apps.catalog.models import Part

    return Part.objects.filter(seller=user, status=Part.Status.ACTIVE).count() < plan.max_active_parts


def can_add_store(user):
    if user.is_admin_role:
        return True
    return user.stores.filter(is_active=True).count() < get_plan(user).max_stores


def commission_for(seller, total):
    """Comisión de la plataforma sobre un pedido, según el plan del vendedor."""
    if seller.is_admin_role:  # Las ventas de la tienda oficial no pagan comisión
        return Decimal("0"), Decimal("0")
    percent = get_plan(seller).commission_percent
    amount = (Decimal(total) * percent / Decimal(100)).quantize(Decimal("0.01"))
    return percent, amount


def _charge(user, amount, token, description):
    result = get_gateway().charge(amount, token, description=description)
    if not result.approved:
        raise BillingError(result.message or "El pago fue rechazado.")
    return result


@transaction.atomic
def subscribe(user, plan, token, card_last4=""):
    if plan.is_free:
        raise BillingError("El plan Gratis no requiere pago; cancela tu plan actual para volver a él.")
    result = _charge(user, plan.price_monthly, token, f"Plan {plan.name} YonkeParts")
    now = timezone.now()
    sub, _ = Subscription.objects.select_for_update().get_or_create(
        user=user, defaults={"plan": plan, "current_period_end": now}
    )
    # Si renueva el mismo plan vigente, se suma el mes al periodo actual
    start = sub.current_period_end if (sub.is_current and sub.plan_id == plan.id) else now
    sub.plan = plan
    sub.status = Subscription.Status.ACTIVE
    sub.current_period_start = now
    sub.current_period_end = start + timedelta(days=30)
    sub.save()
    Charge.objects.create(
        user=user, kind=Charge.Kind.SUBSCRIPTION, description=f"Plan {plan.name} (30 días)",
        amount=plan.price_monthly, provider_reference=result.reference, card_last4=card_last4[-4:],
    )
    return sub


def cancel_subscription(user):
    try:
        sub = user.subscription
    except Subscription.DoesNotExist:
        raise BillingError("No tienes un plan de pago.")
    sub.status = Subscription.Status.CANCELLED
    sub.save(update_fields=["status", "updated_at"])
    return sub


@transaction.atomic
def boost_part(user, part, token="", card_last4=""):
    """Destaca una pieza: usa un crédito del plan si hay; si no, cobra el precio del destacado."""
    if part.seller_id != user.id and not user.is_admin_role:
        raise BillingError("Solo puedes destacar tus propias piezas.")
    if part.status != part.Status.ACTIVE:
        raise BillingError("Solo se pueden destacar piezas activas.")
    current = Boost.active().filter(part=part).order_by("-ends_at").first()
    starts = current.ends_at if current else timezone.now()  # Se encadena si ya está destacada
    ends = starts + timedelta(days=settings.YP["BOOST_DAYS"])

    if user.is_admin_role:
        source = Boost.Source.ADMIN
    elif usage(user)["boosts_left"] > 0:
        source = Boost.Source.PLAN
    else:
        if not token:
            raise BillingError("Ya usaste los destacados de tu plan este mes. Paga el destacado para continuar.")
        price = Decimal(settings.YP["BOOST_PRICE"])
        result = _charge(user, price, token, f"Destacado: {part.title}")
        Charge.objects.create(
            user=user, kind=Charge.Kind.BOOST, description=f"Destacado {settings.YP['BOOST_DAYS']} días: {part.title}"[:150],
            amount=price, provider_reference=result.reference, card_last4=card_last4[-4:],
        )
        source = Boost.Source.PAID
    return Boost.objects.create(part=part, user=user, source=source, starts_at=starts, ends_at=ends)


def badge_for(user):
    """Nombre del plan si da insignia pública (ej. 'Pro'), si no None."""
    plan = get_plan(user)
    return plan.name if plan.has_badge else None
