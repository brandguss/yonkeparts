"""API de publicidad de vendedores (compra, mis anuncios) y revisión del admin."""
from datetime import date

from django.db.models import F
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsAdminRole

from . import services
from .models import AdCampaign, AdCity, AdFormat
from . import pricing
from .serializers import AdCampaignSerializer, AdCityPricingSerializer, AdCitySerializer, AdFormatSerializer


def _weeks(raw):
    if isinstance(raw, str):
        raw = [w for w in raw.split(",") if w]
    try:
        return [date.fromisoformat(str(w)) for w in raw or []]
    except ValueError:
        raise services.AdError("Fecha de semana inválida.") from None


def _format_city(request_data):
    # En la URL se usa "ad_format": DRF reserva "?format=" para elegir JSON/HTML
    fmt = get_object_or_404(AdFormat, code=request_data.get("ad_format") or request_data.get("format"), is_active=True)
    city = get_object_or_404(AdCity, pk=request_data.get("city"))
    return fmt, city


class AdOptionsView(APIView):
    """GET /api/ads/options/ — formatos, ciudades abiertas, mis destinos (tiendas, piezas, paquetes) y mi descuento."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from apps.billing.services import get_plan
        from apps.catalog.models import Bundle, Part
        from apps.stores.models import Store

        user = request.user
        plan = get_plan(user)
        return Response({
            "formats": AdFormatSerializer(AdFormat.objects.filter(is_active=True), many=True).data,
            "cities": AdCityPricingSerializer(services.open_cities(), many=True).data,
            "tier_notice_days": pricing.notice_days(),
            "targets": {
                "store": [{"id": s.id, "label": s.name} for s in Store.objects.filter(owner=user, is_active=True)],
                "part": [{"id": p.id, "label": p.title} for p in Part.objects.filter(seller=user, status=Part.Status.ACTIVE).order_by("-created_at")[:200]],
                "bundle": [{"id": b.id, "label": b.title} for b in Bundle.objects.filter(seller=user, status=Bundle.Status.ACTIVE)],
            },
            "plan": plan.name,
            "discount_percent": str(services.PLAN_DISCOUNT.get(plan.code, 0)),
            "free_every": services.FREE_EVERY,
            "plan_credit": {code: fmt for code, fmt in services.PLAN_CREDIT.items()}.get(plan.code),
        })


class AdAvailabilityView(APIView):
    """GET /api/ads/availability/?ad_format=banner&city=<id> — próximas 8 semanas con lugares libres."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        fmt, city = _format_city(request.query_params)
        return Response(services.availability(fmt, city, request.user))


class AdQuoteView(APIView):
    """POST /api/ads/quote/ {format, city, weeks: ["2026-12-07", ...]} — precio de la ciudad con descuentos."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        fmt = get_object_or_404(AdFormat, code=request.data.get("format"), is_active=True)
        city = AdCity.objects.filter(pk=request.data.get("city")).first() if str(request.data.get("city", "")).isdigit() else None
        try:
            return Response(services.quote(request.user, fmt, _weeks(request.data.get("weeks")), city))
        except services.AdError as exc:
            return Response({"detail": str(exc)}, status=400)


class AdCampaignListView(APIView):
    """
    GET  /api/ads/campaigns/   mis anuncios
    POST /api/ads/campaigns/   multipart: format, city, weeks (coma), title, subtitle, cta_text,
                               target_type, target_id, image, token, card_last4, accept_guidelines
    """

    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        qs = AdCampaign.objects.filter(seller=request.user).select_related("format", "city", "store", "seller").prefetch_related("slots")
        return Response(AdCampaignSerializer(qs, many=True, context={"request": request}).data)

    def post(self, request):
        from apps.legal.services import require_current_consent

        require_current_consent(request.user)
        if str(request.data.get("accept_guidelines")).lower() not in ("true", "1", "on"):
            return Response({"detail": "Debes aceptar los lineamientos de publicidad."}, status=400)
        image = request.FILES.get("image")
        if not image:
            return Response({"detail": "Sube la imagen del anuncio."}, status=400)
        title = (request.data.get("title") or "").strip()
        if len(title) < 4:
            return Response({"detail": "Escribe un título de al menos 4 letras."}, status=400)
        fmt, city = _format_city(request.data)
        try:
            campaign = services.create_campaign(
                request.user, fmt=fmt, city=city, weeks=_weeks(request.data.get("weeks")), image=image,
                token=request.data.get("token", ""), card_last4=str(request.data.get("card_last4", "")),
                content={
                    "title": title[:60], "subtitle": (request.data.get("subtitle") or "").strip()[:120],
                    "cta_text": (request.data.get("cta_text") or "").strip()[:24],
                    "target_type": request.data.get("target_type"), "target_id": request.data.get("target_id"),
                },
            )
        except services.AdError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(AdCampaignSerializer(campaign, context={"request": request}).data, status=status.HTTP_201_CREATED)


class AdCampaignDetailView(APIView):
    """PATCH /api/ads/campaigns/<id>/ (corregir) · POST .../cancel/ (cancelar y reembolsar)."""

    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def _get(self, request, pk):
        return get_object_or_404(AdCampaign, pk=pk, seller=request.user)

    def get(self, request, pk):
        return Response(AdCampaignSerializer(self._get(request, pk), context={"request": request}).data)

    def patch(self, request, pk):
        campaign = self._get(request, pk)
        content = {k: request.data[k] for k in ("title", "subtitle", "cta_text", "target_type", "target_id") if k in request.data}
        try:
            services.update_campaign(campaign, content, request.FILES.get("image"))
        except services.AdError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(AdCampaignSerializer(campaign, context={"request": request}).data)


class AdCancelView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        campaign = get_object_or_404(AdCampaign, pk=pk, seller=request.user)
        try:
            services.cancel_and_refund(campaign, "Lo cancelaste antes de que se aprobara.")
        except services.AdError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(AdCampaignSerializer(campaign, context={"request": request}).data)


class AdClickView(APIView):
    """POST /api/ads/<id>/click/ — clic en un anuncio de vendedor."""

    permission_classes = [permissions.AllowAny]
    throttle_scope = "lead"

    def post(self, request, pk):
        AdCampaign.objects.filter(pk=pk, status=AdCampaign.Status.APPROVED).update(clicks=F("clicks") + 1)
        return Response({"ok": True})


class AdImpressionView(APIView):
    """POST /api/ads/impressions/ {ads: [ids], banners: [ids]} — anuncios que sí aparecieron en pantalla."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_scope = "lead"

    def post(self, request):
        counted = services.count_impressions(request, request.data.get("ads") or [], request.data.get("banners") or [])
        return Response({"counted": counted})


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------
class PanelAdListView(APIView):
    """GET /api/panel/ads/?status=en_revision — bandeja de revisión."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        qs = AdCampaign.objects.select_related("format", "city", "store", "seller").prefetch_related("slots")
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        return Response({
            "pending": services.pending_count(),
            "results": AdCampaignSerializer(qs[:100], many=True, context={"request": request}).data,
        })


class PanelAdReviewView(APIView):
    """POST /api/panel/ads/<id>/review/ {approve: bool, reason}"""

    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        campaign = get_object_or_404(AdCampaign, pk=pk)
        try:
            services.review_campaign(campaign, request.user, request.data.get("approve") is True, request.data.get("reason", ""))
        except services.AdError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(AdCampaignSerializer(campaign, context={"request": request}).data)


class PanelAdCalendarView(APIView):
    """GET /api/panel/ads/calendar/?city=<id> — ocupación por semana."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        cities = list(AdCity.objects.all())
        city = next((c for c in cities if str(c.id) == request.query_params.get("city")), cities[0] if cities else None)
        return Response({
            "cities": AdCityPricingSerializer(cities, many=True).data,
            "thresholds": {str(k): v for k, v in pricing.thresholds().items()},
            "city": city.id if city else None,
            "calendar": services.calendar(city) if city else [],
        })


class PanelAdCityTierView(APIView):
    """POST /api/panel/ads/cities/<id>/tier/ {tier: "lanzamiento"|"crecimiento"|"normal"|"auto"}"""

    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        city = get_object_or_404(AdCity, pk=pk)
        try:
            pricing.set_manual_tier(city, request.data.get("tier", ""))
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(AdCityPricingSerializer(city).data)
