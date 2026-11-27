"""Mi garage y clasificados de autos."""
import django_filters
from django.db.models import F, Prefetch, Q
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsOwnerOrAdmin

from .models import Vehicle, VehicleImage, VehicleListing
from .serializers import (
    VehicleListingDetailSerializer,
    VehicleListingListSerializer,
    VehicleListingWriteSerializer,
    VehicleSerializer,
)


class GarageViewSet(viewsets.ModelViewSet):
    """/api/garage/ — autos del usuario. POST /api/garage/<id>/primary/ lo marca como principal."""

    serializer_class = VehicleSerializer
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    pagination_class = None

    def get_queryset(self):
        return Vehicle.objects.filter(owner=self.request.user).select_related("make")

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def perform_destroy(self, instance):
        was_primary = instance.is_primary
        instance.delete()
        if was_primary:
            nxt = Vehicle.objects.filter(owner=self.request.user).first()
            if nxt:
                nxt.is_primary = True
                nxt.save()

    @action(detail=True, methods=["post"])
    def primary(self, request, pk=None):
        vehicle = self.get_object()
        vehicle.is_primary = True
        vehicle.save()
        return Response(self.get_serializer(vehicle).data)


class VehicleListingFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="filter_q")
    make = django_filters.CharFilter(field_name="make__slug")
    model = django_filters.CharFilter(field_name="model", lookup_expr="icontains")
    year_min = django_filters.NumberFilter(field_name="year", lookup_expr="gte")
    year_max = django_filters.NumberFilter(field_name="year", lookup_expr="lte")
    price_min = django_filters.NumberFilter(field_name="price", lookup_expr="gte")
    price_max = django_filters.NumberFilter(field_name="price", lookup_expr="lte")
    state = django_filters.CharFilter(field_name="location_state")
    city = django_filters.CharFilter(field_name="location_city", lookup_expr="icontains")
    store = django_filters.CharFilter(field_name="store__slug")
    seller = django_filters.CharFilter(field_name="seller__username", lookup_expr="iexact")

    class Meta:
        model = VehicleListing
        fields = ["condition", "transmission", "fuel", "body_type", "status"]

    def filter_q(self, queryset, name, value):
        for term in value.split()[:6]:
            queryset = queryset.filter(
                Q(model__icontains=term) | Q(make__name__icontains=term) | Q(version__icontains=term) | Q(description__icontains=term)
            )
        return queryset


class VehicleListingViewSet(viewsets.ModelViewSet):
    """
    /api/vehicles/            clasificados públicos (filtros) · POST anunciar
    /api/vehicles/<id>/       detalle · PATCH · DELETE
    /api/vehicles/mine/       mis anuncios
    """

    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsOwnerOrAdmin]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    filterset_class = VehicleListingFilter
    search_fields = []
    ordering_fields = ["created_at", "price", "year", "mileage_km"]
    ordering = ["-created_at"]
    owner_field = "seller"

    def get_queryset(self):
        qs = VehicleListing.objects.select_related("make", "store", "seller", "address").prefetch_related(
            Prefetch("images", queryset=VehicleImage.objects.order_by("order", "id"))
        )
        user = self.request.user
        if self.action == "list":
            return qs.public()
        if self.action == "mine":
            return qs.filter(seller=user)
        if user.is_authenticated and user.is_admin_role:
            return qs
        if self.action == "retrieve":
            public_ids = VehicleListing.objects.public().values("pk")
            return qs.filter(Q(pk__in=public_ids) | Q(seller=user)) if user.is_authenticated else qs.filter(pk__in=public_ids)
        return qs.filter(seller=user) if user.is_authenticated else qs.none()

    def get_serializer_class(self):
        if self.action in ("list", "mine"):
            return VehicleListingListSerializer
        if self.action == "retrieve":
            return VehicleListingDetailSerializer
        return VehicleListingWriteSerializer

    def _detail(self, listing):
        listing = self.get_queryset().model.objects.select_related("make", "store", "seller", "address").get(pk=listing.pk)
        return VehicleListingDetailSerializer(listing, context=self.get_serializer_context()).data

    def create(self, request, *args, **kwargs):
        from apps.legal.services import require_current_consent

        require_current_consent(request.user)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        listing = serializer.save()
        return Response(self._detail(listing), status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        serializer = self.get_serializer(self.get_object(), data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        return Response(self._detail(serializer.save()))

    def retrieve(self, request, *args, **kwargs):
        listing = self.get_object()
        if not (request.user.is_authenticated and listing.seller_id == request.user.id):
            VehicleListing.objects.filter(pk=listing.pk).update(views_count=F("views_count") + 1)
        return Response(VehicleListingDetailSerializer(listing, context=self.get_serializer_context()).data)

    @action(detail=False, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def mine(self, request):
        qs = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @action(detail=True, methods=["post"], url_path="status")
    def set_status(self, request, pk=None):
        listing = self.get_object()
        new_status = request.data.get("status")
        if new_status not in VehicleListing.Status.values:
            return Response({"detail": "Estado inválido."}, status=status.HTTP_400_BAD_REQUEST)
        listing.status = new_status
        listing.save(update_fields=["status", "updated_at"])
        return Response(self._detail(listing))

    @action(detail=True, methods=["delete"], url_path=r"images/(?P<image_id>\d+)")
    def delete_image(self, request, pk=None, image_id=None):
        listing = self.get_object()
        VehicleImage.objects.filter(listing=listing, pk=image_id).delete()
        return Response(self._detail(listing))


class VehicleMetaView(APIView):
    """Opciones para formularios y filtros de autos."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        def opts(choices):
            return [{"value": v, "label": l} for v, l in choices]

        return Response(
            {
                "conditions": opts(VehicleListing.Condition.choices),
                "documents": opts(VehicleListing.Documents.choices),
                "transmissions": opts(VehicleListing.Transmission.choices),
                "fuels": opts(VehicleListing.Fuel.choices),
                "bodies": opts(VehicleListing.Body.choices),
            }
        )
