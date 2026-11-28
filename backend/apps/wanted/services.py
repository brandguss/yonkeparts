"""
Reglas de «Busco esta pieza»:
- El comprador tiene hasta 5 solicitudes abiertas; cada una dura 15 días.
- Se avisa a los vendedores del mismo estado que manejan esa marca (o la categoría), primero los de la ciudad,
  hasta 60 avisos por solicitud. No se comparte el teléfono del comprador: él decide a quién contactar.
- Cada vendedor responde una vez por solicitud. Plan Gratis: 15 respuestas al mes; Pro y Yonke sin límite.
- El comprador elige una respuesta («Me quedo con esta») o la cierra («Ya la conseguí»).
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone

from .models import PartRequest, RequestResponse

MAX_OPEN = 5
MAX_NOTIFY = 60


class WantedError(Exception):
    pass


def free_responses_limit():
    return int(settings.YP["WANTED_FREE_RESPONSES"])


def responses_left(seller):
    """None = sin límite."""
    from apps.billing.services import get_plan

    if get_plan(seller).code != "gratis":
        return None
    start = timezone.localdate().replace(day=1)
    used = RequestResponse.objects.filter(seller=seller, created_at__date__gte=start).count()
    return max(free_responses_limit() - used, 0)


def seller_regions(user):
    """Estados y ciudades donde vende el usuario (sus tiendas, tiendas donde trabaja y sus direcciones)."""
    from apps.accounts.models import Address
    from apps.stores.models import Store

    stores = Store.objects.filter(Q(owner=user) | Q(members__user=user, members__status="activo"), is_active=True)
    rows = list(stores.exclude(address__isnull=True).values_list("address__state", "address__city"))
    rows += list(Address.objects.filter(user=user).values_list("state", "city"))
    return {s for s, _ in rows if s}, {c.lower() for _, c in rows if c}


def create_request(buyer, data, image=None):
    from apps.common.utils import optimize_image

    if PartRequest.objects.filter(buyer=buyer, status=PartRequest.Status.OPEN, expires_at__gt=timezone.now()).count() >= MAX_OPEN:
        raise WantedError(f"Tienes {MAX_OPEN} solicitudes abiertas. Cierra alguna para pedir otra.")
    title = " ".join(str(data.get("title") or "").split())
    if len(title) < 4:
        raise WantedError("Escribe qué pieza buscas (por ejemplo: «Faro izquierdo»).")
    if not data.get("state") or not data.get("city"):
        raise WantedError("Indica tu ciudad para avisar a los yonkes de tu zona.")
    request = PartRequest.objects.create(
        buyer=buyer, title=title[:120], make_id=data.get("make") or None, category_id=data.get("category") or None,
        vehicle_model=str(data.get("vehicle_model") or "")[:60].strip(), year=int(data["year"]) if str(data.get("year") or "").isdigit() else None,
        details=str(data.get("details") or "")[:500].strip(), state=data["state"], city=str(data["city"])[:80],
        image=optimize_image(image, max_side=1400) if image else None,
    )
    transaction.on_commit(lambda: notify_sellers(request))
    return request


def candidate_sellers(request):
    """Vendedores a quienes avisar: del mismo estado, con piezas activas de la marca (o categoría); ciudad primero."""
    from apps.catalog.models import Part

    parts = Part.objects.filter(status=Part.Status.ACTIVE, location_state=request.state, seller__is_active=True).exclude(seller=request.buyer)
    if request.make_id:
        parts = parts.filter(Q(make_id=request.make_id) | Q(make__isnull=True))
    elif request.category_id:
        parts = parts.filter(category_id=request.category_id)
    rows = (
        parts.values("seller_id")
        .annotate(n=Count("id"), local=Count("id", filter=Q(location_city__iexact=request.city)))
        .order_by("-local", "-n")[:MAX_NOTIFY]
    )
    ids = [r["seller_id"] for r in rows]
    return list(get_user_model().objects.filter(pk__in=ids))


def notify_sellers(request):
    from apps.notifications.models import Notification
    from apps.notifications.services import notify

    sellers = candidate_sellers(request)
    vehicle = f" para {request.vehicle_label}" if request.vehicle_label else ""
    for seller in sellers:
        notify(
            seller, Notification.Kind.SALE, f"Buscan: {request.title}{vehicle}",
            f"Un comprador de {request.city} la necesita. Si la tienes, respóndele con tu precio.",
            link=f"/panel/solicitudes?ver={request.id}", icon="fa-hand",
        )
    PartRequest.objects.filter(pk=request.pk).update(notified_sellers=len(sellers))
    return len(sellers)


def respond(request, seller, data):
    from apps.catalog.models import Part
    from apps.notifications.models import Notification
    from apps.notifications.services import notify
    from apps.stores.models import Store

    if not request.is_open:
        raise WantedError("Esta solicitud ya se cerró.")
    if request.buyer_id == seller.id:
        raise WantedError("No puedes responder tu propia solicitud.")
    left = responses_left(seller)
    if left == 0:
        raise WantedError(f"Usaste tus {free_responses_limit()} respuestas del mes del plan Gratis. Con Pro respondes sin límite.")
    try:
        price = round(float(str(data.get("price", "")).replace(",", "")), 2)
    except ValueError:
        price = 0
    if price < 1:
        raise WantedError("Pon tu precio.")
    part = None
    if data.get("part"):
        part = Part.objects.filter(pk=data["part"], seller=seller).first()
        if not part:
            raise WantedError("Esa pieza no es tuya.")
    store = None
    if data.get("store"):
        store = Store.objects.filter(pk=data["store"], owner=seller, is_active=True).first()
    elif part and part.store_id:
        store = part.store
    else:
        store = Store.objects.filter(owner=seller, is_active=True).order_by("created_at").first()
    condition = data.get("condition") if data.get("condition") in Part.Condition.values else Part.Condition.USED
    try:
        with transaction.atomic():  # Punto de guardado: un duplicado no rompe la transacción del request
            response = RequestResponse.objects.create(
                request=request, seller=seller, store=store, part=part, price=price, condition=condition,
                message=" ".join(str(data.get("message") or "").split())[:300],
            )
    except IntegrityError:
        raise WantedError("Ya respondiste esta solicitud.") from None
    who = store.name if store else seller.username
    notify(
        request.buyer, Notification.Kind.PURCHASE, f"¡{who} tiene tu {request.title}!",
        f"Te ofrece ${price:,.0f} ({Part.Condition(condition).label.lower()}). Contáctalo desde tu solicitud.",
        link=f"/panel/busco/{request.id}", icon="fa-hand-holding",
    )
    return response


def choose(request, response):
    from apps.notifications.models import Notification
    from apps.notifications.services import notify

    if response.request_id != request.id:
        raise WantedError("Esa respuesta no es de esta solicitud.")
    request.chosen, request.status = response, PartRequest.Status.FOUND
    request.save(update_fields=["chosen", "status", "updated_at"])
    notify(
        response.seller, Notification.Kind.SALE, f"Te eligieron para «{request.title}»",
        "El comprador se quedó con tu oferta. Si te escribe, ya sabes quién es; si cierran por fuera, regístrala en «Ventas por fuera».",
        link="/panel/solicitudes?vista=respondidas", icon="fa-handshake",
    )
    return request


def close(request, found=False):
    request.status = PartRequest.Status.FOUND if found else PartRequest.Status.CLOSED
    request.save(update_fields=["status", "updated_at"])
    return request


def expire_old(now=None):
    """notifications_daily: vence las solicitudes que pasaron sus 15 días."""
    now = now or timezone.now()
    return PartRequest.objects.filter(status=PartRequest.Status.OPEN, expires_at__lte=now).update(status=PartRequest.Status.EXPIRED)


def inbox(seller, scope="state", make=None):
    """Solicitudes abiertas para un vendedor: de su estado (o ciudad), sin las propias, recientes primero."""
    states, cities = seller_regions(seller)
    qs = PartRequest.objects.filter(status=PartRequest.Status.OPEN, expires_at__gt=timezone.now()).exclude(buyer=seller)
    if states:
        qs = qs.filter(state__in=states)
    if scope == "city" and cities:
        city_q = Q()
        for c in cities:
            city_q |= Q(city__iexact=c)
        qs = qs.filter(city_q)
    if make:
        qs = qs.filter(Q(make__slug=make) | Q(make__isnull=True))
    return qs.select_related("make", "category", "buyer").annotate(responses_total=Count("responses"))

