"""
Precio de la publicidad según el tráfico de cada ciudad.

- Se mide con las personas distintas que abren el inicio de la ciudad cada día (CityVisit), promediadas
  por semana en los últimos 28 días.
- Niveles: lanzamiento → crecimiento → normal. Los umbrales están en settings.YP (AD_TRAFFIC_*).
- Para subir: el promedio debe pasar el umbral con al menos 14 días de datos. Se avisa a los anunciantes
  y el precio nuevo aplica 7 días después; lo que se compra antes conserva su precio en todas sus semanas.
- Para bajar: el promedio debe caer por debajo del 70 % del umbral del nivel actual (evita que el precio
  suba y baje cada semana). Bajar aplica de inmediato.
- El admin puede fijar el nivel a mano por ciudad (tier_locked).
"""
import re
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError
from django.utils import timezone

from .models import TIER_ORDER, AdCampaign, AdCity, AdFormat, CityVisit, PriceTier, city_key

WINDOW_DAYS = 28
MIN_DAYS_TO_RAISE = 14
DOWN_FACTOR = 0.7
KEEP_VISITS_DAYS = 60
BOT_RE = re.compile(r"bot|crawl|spider|slurp|preview|monitor|headless|curl|wget|python-requests", re.I)


def thresholds():
    """Visitas por semana desde las que aplica cada nivel."""
    yp = settings.YP
    return {
        PriceTier.LAUNCH: 0,
        PriceTier.GROWTH: int(yp["AD_TRAFFIC_GROWTH"]),
        PriceTier.NORMAL: int(yp["AD_TRAFFIC_NORMAL"]),
    }


def notice_days():
    return int(settings.YP["AD_TIER_NOTICE_DAYS"])


def _rank(tier):
    return TIER_ORDER.index(tier) if tier in TIER_ORDER else 0


def tier_label(tier):
    return PriceTier(tier).label if tier else ""


# ---------------------------------------------------------------------------
# Medición
# ---------------------------------------------------------------------------
def find_city(state, city):
    if not city:
        return None
    return AdCity.objects.filter(key=city_key(state, city), is_open=True).first()


def record_visit(request, state, city):
    """Cuenta una visita al inicio de la ciudad (una por persona al día). Ignora bots, admins y equipo."""
    ua = request.META.get("HTTP_USER_AGENT", "")
    if not ua or BOT_RE.search(ua):
        return False
    user = request.user if request.user.is_authenticated else None
    if user and (user.is_staff or getattr(user, "is_admin_role", False)):
        return False
    ad_city = find_city(state, city)
    if not ad_city:
        return False
    from apps.leads.services import visitor_hash

    visitor = visitor_hash(request)
    today = timezone.localdate()
    # La caché evita ir a la base en cada recarga del mismo visitante
    if not cache.add(f"yp:visit:{ad_city.pk}:{today}:{visitor}", 1, 60 * 60 * 26):
        return False
    try:
        CityVisit.objects.get_or_create(city=ad_city, day=today, visitor=visitor)
    except IntegrityError:  # Dos peticiones a la vez del mismo visitante
        return False
    return True


def measure(city, today=None):
    """(visitas por semana, días con datos) de los últimos 28 días, sin contar hoy (día incompleto)."""
    today = today or timezone.localdate()
    start = today - timedelta(days=WINDOW_DAYS)
    visits = CityVisit.objects.filter(city=city, day__gte=start, day__lt=today)
    first = visits.order_by("day").values_list("day", flat=True).first()
    if not first:
        return 0, 0
    days = (today - first).days
    total = visits.count()
    # Con menos de 7 días se promedia como si fuera una semana completa (no infla el número)
    weekly = round(total * 7 / max(days, 7))
    return weekly, days


def target_tier(weekly, current):
    """Nivel que corresponde al tráfico, con margen para no bajar por una semana floja."""
    limits = thresholds()
    by_traffic = PriceTier.LAUNCH
    for tier in TIER_ORDER:
        if weekly >= limits[tier]:
            by_traffic = tier
    if _rank(by_traffic) >= _rank(current):
        return by_traffic
    # Bajar solo si cae claramente por debajo del umbral del nivel actual
    if weekly < limits[current] * DOWN_FACTOR:
        return by_traffic
    return current


# ---------------------------------------------------------------------------
# Actualización diaria
# ---------------------------------------------------------------------------
def update_city(city, today=None):
    """Recalcula el tráfico y el nivel de una ciudad. Devuelve 'up', 'down', 'pending', 'cancel' o ''."""
    from apps.notifications import events

    today = today or timezone.localdate()
    weekly, days = measure(city, today)
    city.weekly_visitors, city.traffic_days, city.traffic_updated_at = weekly, days, timezone.now()
    change = ""
    if not city.tier_locked:
        target = target_tier(weekly, city.price_tier)
        if _rank(target) < _rank(city.price_tier):
            # Baja de precio: inmediata y sin aviso (es a favor del vendedor)
            city.price_tier, city.tier_since = target, today
            city.pending_tier, city.pending_from = "", None
            change = "down"
        elif _rank(target) > _rank(city.price_tier) and days >= MIN_DAYS_TO_RAISE:
            if city.pending_tier and city.pending_from and city.pending_from <= today:
                # Se cumplió el aviso: aplica el nivel anunciado (o el que corresponda si es menor)
                city.price_tier = city.pending_tier if _rank(city.pending_tier) <= _rank(target) else target
                city.tier_since = today
                city.pending_tier, city.pending_from = "", None
                change = "up"
            elif city.pending_tier != target:
                city.pending_tier, city.pending_from = target, today + timedelta(days=notice_days())
                change = "pending"
        elif city.pending_tier:
            # El tráfico ya no alcanza para subir: se cancela el aviso
            city.pending_tier, city.pending_from = "", None
            change = "cancel"
    city.save()
    if change == "pending":
        events.ad_price_rising(city, advertisers(city))
    elif change in ("up", "down"):
        events.ad_price_changed(city, change)
    return change


def run_daily(today=None):
    today = today or timezone.localdate()
    changes = {}
    for city in AdCity.objects.filter(is_open=True):
        result = update_city(city, today)
        if result:
            changes[str(city)] = result
    CityVisit.objects.filter(day__lt=today - timedelta(days=KEEP_VISITS_DAYS)).delete()
    return changes


def advertisers(city):
    """Vendedores que se han anunciado en la ciudad en los últimos 90 días (se les avisa si sube el precio)."""
    from django.contrib.auth import get_user_model

    since = timezone.now() - timedelta(days=90)
    ids = AdCampaign.objects.filter(city=city, created_at__gte=since).values_list("seller_id", flat=True).distinct()
    return list(get_user_model().objects.filter(pk__in=ids, is_active=True))


def set_manual_tier(city, tier):
    """El admin fija el nivel ('auto' lo devuelve al cálculo por tráfico)."""
    if tier == "auto":
        city.tier_locked = False
        city.save(update_fields=["tier_locked"])
        update_city(city)
        return city
    if tier not in PriceTier.values:
        raise ValueError("Nivel inválido.")
    city.price_tier, city.tier_since, city.tier_locked = tier, timezone.localdate(), True
    city.pending_tier, city.pending_from = "", None
    city.save()
    return city


# ---------------------------------------------------------------------------
# Lo que ve el vendedor
# ---------------------------------------------------------------------------
def city_pricing(city):
    """Nivel actual, precio por formato, avance hacia el siguiente nivel y aviso de subida."""
    limits = thresholds()
    rank = _rank(city.price_tier)
    nxt = TIER_ORDER[rank + 1] if rank + 1 < len(TIER_ORDER) else None
    formats = list(AdFormat.objects.filter(is_active=True))
    data = {
        "tier": city.price_tier,
        "tier_label": tier_label(city.price_tier),
        "is_full_price": city.price_tier == PriceTier.NORMAL,
        "locked": city.tier_locked,
        "weekly_visitors": city.weekly_visitors,
        "traffic_days": city.traffic_days,
        "prices": {f.code: str(f.price_for(city.price_tier)) for f in formats},
        "full_prices": {f.code: str(f.price_week) for f in formats},
        "next": None,
        "pending": None,
    }
    if nxt and not city.tier_locked:
        data["next"] = {
            "tier": str(nxt), "label": tier_label(nxt), "at_visitors": limits[nxt],
            "prices": {f.code: str(f.price_for(nxt)) for f in formats},
        }
    if city.pending_tier and city.pending_from:
        data["pending"] = {
            "tier": city.pending_tier, "label": tier_label(city.pending_tier), "from": city.pending_from.isoformat(),
            "prices": {f.code: str(f.price_for(city.pending_tier)) for f in formats},
        }
    return data


def lowest_price(state, city, fmt_code):
    """Precio actual de un formato en la ciudad (o el de lanzamiento si no hay ciudad), para el inicio."""
    fmt = AdFormat.objects.filter(code=fmt_code, is_active=True).first()
    if not fmt:
        return None
    ad_city = find_city(state, city)
    return str(fmt.price_for(ad_city.price_tier if ad_city else PriceTier.LAUNCH))
