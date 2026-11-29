"""Home (banners + ofertas destacadas + recientes) y gestión de ofertas/banners."""
import json

from django.core.cache import cache
from django.core.serializers.json import DjangoJSONEncoder
from django.db.models import Exists, OuterRef
from rest_framework import permissions, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Category, Part
from apps.catalog.serializers import CategorySerializer, PartListSerializer
from apps.catalog.views import PUBLIC_Q
from apps.common.permissions import IsAdminRole
from apps.stores.models import Store
from apps.vehicles.models import VehicleListing
from apps.vehicles.serializers import VehicleListingListSerializer
from apps.stores.serializers import StoreMiniSerializer

from .models import Banner, Offer
from .serializers import BannerSerializer, OfferSerializer


class HomeView(APIView):
    """Todo el contenido del home en una sola llamada. ?state=&city= para banners de la zona."""

    permission_classes = [permissions.AllowAny]

    def _bundles(self, ctx):
        """Paquetes que hoy se pueden surtir completos (máx. 4)."""
        from apps.catalog.models import Bundle
        from apps.catalog.serializers import BundleSerializer

        qs = Bundle.objects.filter(status=Bundle.Status.ACTIVE, seller__is_active=True).select_related("store", "seller").prefetch_related(
            "items__part__images", "items__part__make", "items__part__address"
        )[:20]
        return BundleSerializer([b for b in qs if b.available_quantity][:4], many=True, context=ctx).data

    def _banners(self, request, ctx):
        """
        Carrusel: anuncios pagados de la ciudad (rotan en orden aleatorio) y después los banners del admin.
        Las vistas no se cuentan aquí: el navegador avisa a /api/ads/impressions/ cuando cada banner aparece.
        """
        from apps.ads import services as ads
        from apps.ads.serializers import ad_as_banner

        state, city = request.query_params.get("state", ""), request.query_params.get("city", "")
        paid = ads.running("banner", state, city)
        banners = list(Banner.visible(state, city)[: max(8 - len(paid), 2)])
        return [ad_as_banner(a, request) for a in paid] + BannerSerializer(banners, many=True, context=ctx).data

    def _cities(self):
        from apps.ads.services import open_cities

        return [{"state": c.state, "city": c.city} for c in open_cities()]

    def _sponsored(self, request):
        """Cuadros patrocinados de la ciudad: se muestran 3 por visita, rotando entre todos los de la semana."""
        from apps.ads import services as ads
        from apps.ads.serializers import ad_as_banner

        shown = ads.running("cuadro", request.query_params.get("state", ""), request.query_params.get("city", ""))[:3]
        return [ad_as_banner(a, request) for a in shown]

    def _ad_prices(self, request):
        """Precio actual de la publicidad en la ciudad (para el «Desde $X por semana» del inicio)."""
        from apps.ads.pricing import lowest_price

        state, city = request.query_params.get("state", ""), request.query_params.get("city", "")
        return {code: lowest_price(state, city, code) for code in ("banner", "cuadro")}

    # Lo que ven todos igual (piezas, ofertas, categorías, autos, paquetes) se guarda 60 s en la caché compartida:
    # con mucha gente a la vez el inicio pasaba de ~15 consultas a 1. Lo que rota en cada visita (anuncios) o depende
    # de la ciudad (precio de anuncios) se calcula siempre. Una pieza nueva aparece en el inicio en menos de 1 minuto.
    CACHE_SECONDS = 60

    def _shared(self, request, ctx):
        key = f"yp:home:v1:{request.scheme}://{request.get_host()}"  # Las fotos llevan URL absoluta con el dominio
        data = cache.get(key)
        if data is not None:
            return data
        base = Part.objects.with_listing_data().filter(PUBLIC_Q)
        any_offer = Offer.objects.active().filter(part=OuterRef("pk"))
        data = {
            # Destacados: solo piezas con destacado (pagado o incluido en el plan)
            "featured": PartListSerializer(base.filter(is_boosted=True).order_by("-created_at")[:8], many=True, context=ctx).data,
            "offers": PartListSerializer(base.filter(Exists(any_offer), is_boosted=False)[:8], many=True, context=ctx).data,
            "latest": PartListSerializer(base.order_by("-created_at")[:12], many=True, context=ctx).data,
            "official_stores": StoreMiniSerializer(Store.objects.filter(is_active=True, is_official=True)[:4], many=True, context=ctx).data,
            "categories": CategorySerializer(Category.objects.all(), many=True).data,
            "vehicles": VehicleListingListSerializer(
                VehicleListing.objects.public().select_related("make", "store", "seller", "address").prefetch_related("images")[:4],
                many=True,
                context=ctx,
            ).data,
            "bundles": self._bundles(ctx),
            # Ciudades con publicidad: el inicio deja elegir la ciudad para ver lo de su zona
            "cities": self._cities(),
        }
        # A JSON simple (sin objetos de DRF) para poder guardarlo en la caché
        data = json.loads(json.dumps(data, cls=DjangoJSONEncoder))
        cache.set(key, data, self.CACHE_SECONDS)
        return data

    def get(self, request):
        from apps.ads.pricing import record_visit

        # Visitas al inicio por ciudad: con ellas se decide el nivel de precio de la publicidad
        record_visit(request, request.query_params.get("state", ""), request.query_params.get("city", ""))
        ctx = {"request": request}
        return Response(
            {
                "banners": self._banners(request, ctx),
                **self._shared(request, ctx),
                "sponsored": self._sponsored(request),
                "ad_prices": self._ad_prices(request),
            }
        )


class OfferViewSet(viewsets.ModelViewSet):
    """
    /api/offers/ — el vendedor gestiona ofertas de sus piezas;
    el admin ve y gestiona todas (y puede destacarlas en el home).
    """

    serializer_class = OfferSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["is_active", "is_featured", "part"]
    search_fields = ["part__title", "title"]

    def get_queryset(self):
        qs = Offer.objects.select_related("part", "part__seller")
        if self.request.user.is_admin_role:
            return qs
        return qs.filter(part__seller=self.request.user)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class AdminBannerViewSet(viewsets.ModelViewSet):
    """/api/panel/banners/ — CRUD de banners del home (solo admin)."""

    serializer_class = BannerSerializer
    permission_classes = [IsAdminRole]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    queryset = Banner.objects.all()
    pagination_class = None

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class BannerClickView(APIView):
    """POST /api/banners/<id>/click/ — cuenta clics para el reporte al anunciante."""

    permission_classes = [permissions.AllowAny]
    throttle_scope = "lead"

    def post(self, request, pk):
        from django.db.models import F

        Banner.objects.filter(pk=pk).update(clicks=F("clicks") + 1)
        return Response({"ok": True})
