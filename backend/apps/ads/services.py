"""
Reglas de la publicidad de vendedores:
- Se vende por semana (lunes a domingo) desde el próximo lunes, hasta 8 semanas adelante.
- Lugares limitados por formato y ciudad; un vendedor tiene un máximo por semana.
- Precio: precio semanal según el tráfico de la ciudad (lanzamiento, crecimiento o normal; ver pricing.py)
  × semanas; cada 4 semanas, 1 gratis; descuento por plan (Pro 10 %, Yonke 20 %);
  el plan Yonke incluye 1 semana de cuadro patrocinado al mes. El precio queda fijo al pagar.
- Vistas: se cuentan cuando el anuncio aparece en pantalla (una por persona cada 30 min).
- Al pagar, el lugar queda apartado y el anuncio pasa a revisión. Rechazado: se corrige y reenvía;
  si no se corrige (o no se revisa) antes de que empiece su primera semana, se reembolsa completo.
"""
import random
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Count, F, Q
from django.utils import timezone

from .models import AdCampaign, AdCity, AdFormat, AdSlot, city_key, monday, week_label

WEEKS_AHEAD = 8
PLAN_DISCOUNT = {"pro": Decimal("10"), "yonke": Decimal("20")}
FREE_EVERY = 4  # Cada 4 semanas compradas, 1 gratis
PLAN_CREDIT = {"yonke": "cuadro"}  # Yonke: 1 semana de cuadro gratis al mes


class AdError(Exception):
    pass


# ---------------------------------------------------------------------------
# Calendario
# ---------------------------------------------------------------------------
def sellable_weeks():
    first = monday() + timedelta(days=7)
    return [first + timedelta(weeks=i) for i in range(WEEKS_AHEAD)]


def _taken(fmt, city, weeks):
    rows = (
        AdSlot.objects.filter(format=fmt, city=city, week_start__in=weeks, campaign__status__in=AdCampaign.HOLDING)
        .values("week_start")
        .annotate(n=Count("id"))
    )
    return {r["week_start"]: r["n"] for r in rows}


def _mine(fmt, city, weeks, seller, exclude=None):
    qs = AdSlot.objects.filter(
        format=fmt, city=city, week_start__in=weeks, campaign__seller=seller, campaign__status__in=AdCampaign.HOLDING
    )
    if exclude:
        qs = qs.exclude(campaign=exclude)
    rows = qs.values("week_start").annotate(n=Count("id"))
    return {r["week_start"]: r["n"] for r in rows}


def availability(fmt, city, seller):
    weeks = sellable_weeks()
    taken, mine = _taken(fmt, city, weeks), _mine(fmt, city, weeks, seller)
    result = []
    for w in weeks:
        free = fmt.slots_per_city - taken.get(w, 0)
        reason = ""
        if free <= 0:
            reason = "Sin lugares"
        elif mine.get(w, 0) >= fmt.max_per_seller:
            reason = "Ya tienes el máximo esa semana"
        result.append({
            "week_start": w.isoformat(), "label": week_label(w), "capacity": fmt.slots_per_city,
            "free": max(free, 0), "mine": mine.get(w, 0), "available": not reason, "reason": reason,
        })
    return result


# ---------------------------------------------------------------------------
# Precio
# ---------------------------------------------------------------------------
def _plan_credit_available(seller, fmt):
    from apps.billing.services import get_plan

    plan = get_plan(seller)
    if PLAN_CREDIT.get(plan.code) != fmt.code:
        return False
    start = timezone.localdate().replace(day=1)
    return not AdCampaign.objects.filter(seller=seller, plan_credit_used=True, created_at__date__gte=start).exclude(
        status=AdCampaign.Status.CANCELLED
    ).exists()


def _pct(value):
    """10 → "10", 12.5 → "12.5" (sin notación científica)."""
    return format(Decimal(value).normalize(), "f")


def quote(seller, fmt, weeks, city=None):
    from apps.billing.services import get_plan

    from .pricing import tier_label

    n = len(weeks)
    if n == 0:
        raise AdError("Elige al menos una semana.")
    plan = get_plan(seller)
    tier = city.price_tier if city else "normal"
    price = fmt.price_for(tier)
    free_weeks = n // FREE_EVERY
    credit = 1 if _plan_credit_available(seller, fmt) and n > free_weeks else 0
    paid_weeks = n - free_weeks - credit
    discount_pct = PLAN_DISCOUNT.get(plan.code, Decimal("0"))
    subtotal = price * paid_weeks
    discount = (subtotal * discount_pct / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    total = subtotal - discount
    lines = [f"{n} semana(s) × ${price}" + ("" if tier == "normal" else f" ({tier_label(tier).lower()})")]
    if free_weeks:
        lines.append(f"{free_weeks} semana(s) gratis por comprar {FREE_EVERY} o más")
    if credit:
        lines.append(f"1 semana incluida en tu plan {plan.name}")
    if discount:
        lines.append(f"{_pct(discount_pct)}% de descuento por plan {plan.name}: −${discount}")
    return {
        "weeks": n, "price_week": str(price), "full_price_week": str(fmt.price_week),
        "tier": tier, "tier_label": tier_label(tier), "free_weeks": free_weeks, "plan_credit": bool(credit),
        "discount_percent": _pct(discount_pct), "discount": str(discount),
        "subtotal": str(price * n), "total": str(total), "lines": lines, "plan": plan.name,
    }


# ---------------------------------------------------------------------------
# Destino del anuncio (siempre dentro de YonkeParts)
# ---------------------------------------------------------------------------
def resolve_target(seller, target_type, target_id):
    """Devuelve (link_url, store) y valida que el destino sea del vendedor."""
    from apps.catalog.models import Bundle, Part
    from apps.stores.models import Store

    try:
        target_id = int(target_id)
    except (TypeError, ValueError):
        raise AdError("Elige a dónde lleva el anuncio.") from None
    if target_type == AdCampaign.Target.STORE:
        store = Store.objects.filter(pk=target_id, owner=seller, is_active=True).first()
        if not store:
            raise AdError("Esa tienda no es tuya o está inactiva.")
        return f"/tiendas/{store.slug}", store
    if target_type == AdCampaign.Target.PART:
        part = Part.objects.filter(pk=target_id, seller=seller, status=Part.Status.ACTIVE).select_related("store").first()
        if not part:
            raise AdError("Esa pieza no es tuya o no está activa.")
        return f"/partes/{part.id}", part.store
    if target_type == AdCampaign.Target.BUNDLE:
        bundle = Bundle.objects.filter(pk=target_id, seller=seller, status=Bundle.Status.ACTIVE).select_related("store").first()
        if not bundle:
            raise AdError("Ese paquete no es tuyo o no está activo.")
        return f"/paquetes/{bundle.id}", bundle.store
    raise AdError("Destino inválido.")


def validate_image(fmt, uploaded):
    """Revisa formato, peso y tamaño mínimo antes de cobrar."""
    from PIL import Image

    if uploaded.size > 3 * 1024 * 1024:
        raise AdError("La imagen debe pesar máximo 3 MB.")
    try:
        img = Image.open(uploaded)
        width, height = img.size
        kind = (img.format or "").upper()
    except Exception:  # noqa: BLE001
        raise AdError("No pudimos leer la imagen. Usa JPG, PNG o WebP.") from None
    finally:
        uploaded.seek(0)
    if kind not in ("JPEG", "PNG", "WEBP"):
        raise AdError("Usa una imagen JPG, PNG o WebP.")
    if width < fmt.min_width or height < fmt.min_height:
        raise AdError(f"La imagen mide {width} × {height} px. Para {fmt.name} se necesita al menos {fmt.min_width} × {fmt.min_height} px.")


def _store_image(uploaded):
    """Optimiza a WEBP y quita metadatos, conservando buena resolución para el carrusel."""
    from apps.common.utils import optimize_image

    return optimize_image(uploaded, max_side=2000, quality=85)


# ---------------------------------------------------------------------------
# Compra, edición, revisión, cancelación
# ---------------------------------------------------------------------------
def create_campaign(seller, *, fmt, city, weeks, content, image, token, card_last4=""):
    from apps.billing.models import Charge
    from apps.orders.gateway import get_gateway

    weeks = sorted(set(weeks))
    allowed = set(sellable_weeks())
    if not weeks or any(w not in allowed for w in weeks):
        raise AdError("Alguna semana ya no está a la venta. Elige de nuevo en el calendario.")
    if not city.is_open:
        raise AdError("Todavía no vendemos publicidad en esa ciudad.")
    link_url, store = resolve_target(seller, content["target_type"], content["target_id"])
    validate_image(fmt, image)

    with transaction.atomic():
        # Bloquea el formato para que dos compras simultáneas no se lleven el mismo lugar
        AdFormat.objects.select_for_update().get(pk=fmt.pk)
        taken, mine = _taken(fmt, city, weeks), _mine(fmt, city, weeks, seller)
        for w in weeks:
            if taken.get(w, 0) >= fmt.slots_per_city:
                raise AdError(f"La semana del {week_label(w)} se acaba de llenar. Elige otra.")
            if mine.get(w, 0) >= fmt.max_per_seller:
                raise AdError(f"Ya tienes el máximo de {fmt.name.lower()} la semana del {week_label(w)}.")
        price = quote(seller, fmt, weeks, city)
        total = Decimal(price["total"])
        reference = ""
        if total > 0:
            result = get_gateway().charge(total, token, description=f"Anuncio {fmt.name} {city}")
            if not result.approved:
                raise AdError(result.message or "El pago fue rechazado.")
            reference = result.reference
            Charge.objects.create(
                user=seller, kind=Charge.Kind.AD, description=f"Anuncio {fmt.name}: {content['title']}"[:150],
                amount=total, provider_reference=reference, card_last4=card_last4[-4:],
            )
        campaign = AdCampaign.objects.create(
            seller=seller, store=store, format=fmt, city=city, image=_store_image(image), link_url=link_url,
            title=content["title"], subtitle=content.get("subtitle", ""), cta_text=content.get("cta_text") or "Ver más",
            target_type=content["target_type"], target_id=int(content["target_id"]),
            amount=total, price_detail=price, plan_credit_used=price["plan_credit"],
            payment_reference=reference, card_last4=card_last4[-4:], first_week=weeks[0], last_week=weeks[-1],
        )
        AdSlot.objects.bulk_create([AdSlot(campaign=campaign, format=fmt, city=city, week_start=w) for w in weeks])
    from apps.notifications import events

    transaction.on_commit(lambda: events.ad_submitted(campaign))
    return campaign


def update_campaign(campaign, content, image=None):
    """El vendedor corrige un anuncio en revisión o rechazado: vuelve a revisión."""
    if campaign.status not in (AdCampaign.Status.REVIEW, AdCampaign.Status.REJECTED):
        raise AdError("Solo puedes cambiar anuncios en revisión o rechazados.")
    if campaign.first_week <= timezone.localdate():
        raise AdError("Su primera semana ya empezó; ya no se puede editar.")
    if "target_type" in content or "target_id" in content:
        link_url, store = resolve_target(
            campaign.seller, content.get("target_type", campaign.target_type), content.get("target_id", campaign.target_id)
        )
        campaign.link_url, campaign.store = link_url, store
        campaign.target_type = content.get("target_type", campaign.target_type)
        campaign.target_id = int(content.get("target_id", campaign.target_id))
    for field in ("title", "subtitle", "cta_text"):
        if field in content:
            setattr(campaign, field, content[field] or ("Ver más" if field == "cta_text" else ""))
    if image:
        validate_image(campaign.format, image)
        campaign.image = _store_image(image)
    was_rejected = campaign.status == AdCampaign.Status.REJECTED
    campaign.status = AdCampaign.Status.REVIEW
    campaign.reject_reason = ""
    campaign.save()
    if was_rejected:
        from apps.notifications import events

        events.ad_submitted(campaign, resubmitted=True)
    return campaign


def review_campaign(campaign, admin, approve, reason=""):
    from apps.notifications import events

    if campaign.status != AdCampaign.Status.REVIEW:
        raise AdError("Este anuncio ya no está en revisión.")
    if not approve and not reason.strip():
        raise AdError("Escribe el motivo del rechazo para que el vendedor pueda corregirlo.")
    campaign.status = AdCampaign.Status.APPROVED if approve else AdCampaign.Status.REJECTED
    campaign.reject_reason = "" if approve else reason.strip()[:300]
    campaign.reviewed_by, campaign.reviewed_at = admin, timezone.now()
    campaign.save(update_fields=["status", "reject_reason", "reviewed_by", "reviewed_at", "updated_at"])
    events.ad_reviewed(campaign)
    return campaign


def cancel_and_refund(campaign, reason):
    """Reembolso completo: el vendedor lo cancela antes de aprobarse, o no se corrigió/revisó a tiempo."""
    from apps.billing.models import Charge
    from apps.notifications import events
    from apps.orders.gateway import get_gateway

    if campaign.status not in (AdCampaign.Status.REVIEW, AdCampaign.Status.REJECTED):
        raise AdError("Solo se pueden cancelar anuncios que no se han aprobado.")
    with transaction.atomic():
        if campaign.amount > 0 and campaign.payment_reference:
            get_gateway().refund(campaign.payment_reference, campaign.amount)
            Charge.objects.create(
                user=campaign.seller, kind=Charge.Kind.AD, description=f"Reembolso anuncio: {campaign.title}"[:150],
                amount=-campaign.amount, provider_reference=f"refund:{campaign.payment_reference}",
            )
        campaign.status = AdCampaign.Status.CANCELLED
        campaign.refunded_at = timezone.now()
        campaign.save(update_fields=["status", "refunded_at", "updated_at"])
    events.ad_cancelled(campaign, reason)
    return campaign


# ---------------------------------------------------------------------------
# Mostrar en el sitio
# ---------------------------------------------------------------------------
def running(fmt_code, state="", city=""):
    """Anuncios aprobados de esta semana para la ciudad, en orden aleatorio (rotación pareja)."""
    if not city:
        return []
    key = city_key(state, city)
    ads = list(
        AdCampaign.objects.filter(
            status=AdCampaign.Status.APPROVED, format__code=fmt_code, city__key=key, slots__week_start=monday()
        ).select_related("store", "seller", "format")
    )
    random.shuffle(ads)
    return ads


IMPRESSION_DEDUPE_SECONDS = 30 * 60


def count_impressions(request, ad_ids=(), banner_ids=()):
    """
    Suma una vista a cada anuncio que el navegador reporta como visto en pantalla.
    La misma persona cuenta una vez por anuncio cada 30 min (el carrusel da vueltas solo).
    """
    from django.core.cache import cache

    from apps.leads.services import visitor_hash
    from apps.marketing.models import Banner

    visitor = visitor_hash(request)

    def fresh(kind, ids):
        clean = {int(i) for i in ids if str(i).isdigit()}
        return [i for i in list(clean)[:20] if cache.add(f"yp:imp:{kind}:{i}:{visitor}", 1, IMPRESSION_DEDUPE_SECONDS)]

    ads = fresh("ad", ad_ids)
    banners = fresh("banner", banner_ids)
    if ads:
        AdCampaign.objects.filter(pk__in=ads, status=AdCampaign.Status.APPROVED).update(impressions=F("impressions") + 1)
    if banners:
        Banner.objects.filter(pk__in=banners).update(impressions=F("impressions") + 1)
    return len(ads) + len(banners)


def report(campaign):
    """Vistas, clics y contactos que recibió la tienda (o la pieza) durante las semanas del anuncio."""
    from apps.leads.models import LeadEvent

    start = timezone.make_aware(timezone.datetime.combine(campaign.first_week, timezone.datetime.min.time()))
    end = start + timedelta(days=(campaign.last_week - campaign.first_week).days + 7)
    leads = LeadEvent.objects.filter(seller=campaign.seller, created_at__gte=start, created_at__lt=end)
    if campaign.store_id:
        leads = leads.filter(store=campaign.store)
    contacts = leads.filter(kind__in=LeadEvent.CONTACT_KINDS).count()
    ctr = round(campaign.clicks * 100 / campaign.impressions, 1) if campaign.impressions else 0
    return {"impressions": campaign.impressions, "clicks": campaign.clicks, "ctr": ctr, "contacts": contacts}


def run_daily(today=None):
    """notifications_daily: reembolsa lo que no se corrigió/revisó a tiempo y cierra lo que terminó."""
    from apps.notifications import events

    today = today or timezone.localdate()
    refunded = finished = 0
    for c in AdCampaign.objects.filter(status__in=[AdCampaign.Status.REVIEW, AdCampaign.Status.REJECTED], first_week__lte=today):
        reason = "No se corrigió antes de que empezara su semana." if c.status == AdCampaign.Status.REJECTED else "No alcanzamos a revisarlo antes de que empezara su semana."
        cancel_and_refund(c, reason)
        refunded += 1
    for c in AdCampaign.objects.filter(status=AdCampaign.Status.APPROVED, last_week__lte=today - timedelta(days=7)):
        c.status = AdCampaign.Status.FINISHED
        c.save(update_fields=["status", "updated_at"])
        events.ad_finished(c, report(c))
        finished += 1
    return refunded, finished


def open_cities():
    return AdCity.objects.filter(is_open=True)


def pending_count():
    return AdCampaign.objects.filter(status=AdCampaign.Status.REVIEW).count()


def calendar(city):
    """Ocupación de las próximas semanas por formato (para el admin)."""
    weeks = [monday()] + sellable_weeks()
    data = []
    for fmt in AdFormat.objects.filter(is_active=True):
        taken = (
            AdSlot.objects.filter(format=fmt, city=city, week_start__in=weeks, campaign__status__in=AdCampaign.HOLDING)
            .values("week_start")
            .annotate(n=Count("id"), approved=Count("id", filter=Q(campaign__status=AdCampaign.Status.APPROVED)))
        )
        by_week = {t["week_start"]: t for t in taken}
        data.append({
            "format": fmt.name, "code": fmt.code, "capacity": fmt.slots_per_city,
            "weeks": [
                {"week_start": w.isoformat(), "label": week_label(w), "taken": by_week.get(w, {}).get("n", 0),
                 "approved": by_week.get(w, {}).get("approved", 0), "current": w == monday()}
                for w in weeks
            ],
        })
    return data
