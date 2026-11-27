"""Home (banners + ofertas destacadas + recientes) y gestión de ofertas/banners."""
from django.db.models import Exists, OuterRef, Q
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
    """Todo el contenido del home en una sola llamada."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        ctx = {"request": request}
        base = Part.objects.with_listing_data().filter(PUBLIC_Q)
        featured_offer = Offer.objects.active().filter(part=OuterRef("pk"), is_featured=True)
        any_offer = Offer.objects.active().filter(part=OuterRef("pk"))
        return Response(
            {
                "banners": BannerSerializer(Banner.visible()[:6], many=True, context=ctx).data,
                # Destacados: piezas con boost (pagado o del plan) + ofertas que el admin destacó
                "featured": PartListSerializer(
                    base.filter(Q(is_boosted=True) | Exists(featured_offer)).order_by("-is_boosted", "-created_at")[:8],
                    many=True,
                    context=ctx,
                ).data,
                "offers": PartListSerializer(
                    base.filter(Exists(any_offer), is_boosted=False).exclude(Exists(featured_offer))[:8],
                    many=True,
                    context=ctx,
                ).data,
                "latest": PartListSerializer(base.order_by("-created_at")[:12], many=True, context=ctx).data,
                "official_stores": StoreMiniSerializer(
                    Store.objects.filter(is_active=True, is_official=True)[:4], many=True, context=ctx
                ).data,
                "categories": CategorySerializer(Category.objects.all(), many=True).data,
                "vehicles": VehicleListingListSerializer(
                    VehicleListing.objects.public().select_related("make", "store", "seller", "address").prefetch_related("images")[:4],
                    many=True,
                    context=ctx,
                ).data,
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
