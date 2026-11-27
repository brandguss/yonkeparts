from rest_framework import mixins, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.common.permissions import IsOwnerOrAdmin, ModeratorReadAdminWrite

from .models import Store
from .serializers import AdminStoreSerializer, StorePrivateSerializer, StoreSerializer, annotate_parts


class StoreViewSet(viewsets.ModelViewSet):
    """
    Tiendas públicas (GET) y gestión de mis tiendas (POST/PATCH/DELETE).
    Rutas: /api/stores/, /api/stores/<slug>/, /api/stores/mine/
    """

    serializer_class = StoreSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsOwnerOrAdmin]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    lookup_field = "slug"
    owner_field = "owner"
    filterset_fields = ["is_official", "is_verified"]
    search_fields = ["name", "description"]

    def get_queryset(self):
        qs = Store.objects.select_related("owner", "address")
        if self.action in ("list", "retrieve"):
            user = self.request.user
            if self.action == "retrieve" and user.is_authenticated:
                # El dueño puede ver su tienda aunque esté desactivada
                return qs.filter(is_active=True) | qs.filter(owner=user)
            return qs.filter(is_active=True)
        return qs

    def get_serializer_class(self):
        if self.action == "mine":
            return StorePrivateSerializer
        return super().get_serializer_class()

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @action(detail=False, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def mine(self, request):
        stores = Store.objects.filter(owner=request.user).select_related("address")
        return Response(self.get_serializer(stores, many=True).data)


class AdminStoreViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet
):
    """Panel: verificar, marcar oficial o desactivar tiendas."""

    serializer_class = AdminStoreSerializer
    permission_classes = [ModeratorReadAdminWrite]
    filterset_fields = ["is_verified", "is_official", "is_active"]
    search_fields = ["name", "owner__username"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return annotate_parts(Store.objects.select_related("owner"))

    def update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return super().update(request, *args, **kwargs)
