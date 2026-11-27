from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsOwnerOrAdmin, ModeratorReadAdminWrite

from .models import FavoriteSeller, FavoriteStore, Store
from .serializers import (
    AdminStoreSerializer,
    SellerProfileSerializer,
    StoreListSerializer,
    StorePrivateSerializer,
    StoreSerializer,
    annotate_listing,
    annotate_parts,
)

User = get_user_model()


class StoreViewSet(viewsets.ModelViewSet):
    """
    Tiendas públicas (GET) y gestión de mis tiendas (POST/PATCH/DELETE).
    Rutas: /api/stores/  (?has_location=true para el mapa)  /api/stores/<slug>/  /api/stores/mine/
    """

    serializer_class = StoreSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsOwnerOrAdmin]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    lookup_field = "slug"
    owner_field = "owner"
    filterset_fields = ["is_official", "is_verified"]
    search_fields = ["name", "description", "address__city"]

    def get_queryset(self):
        qs = Store.objects.select_related("owner", "address")
        if self.action == "list":
            qs = annotate_listing(qs.filter(is_active=True)).order_by("-is_official", "-is_verified", "name")
            state = self.request.query_params.get("state")
            if state:
                qs = qs.filter(address__state=state)
            if self.request.query_params.get("has_location") == "true":
                qs = qs.filter(address__latitude__isnull=False)
            return qs
        if self.action == "retrieve":
            user = self.request.user
            if user.is_authenticated:
                # El dueño puede ver su tienda aunque esté desactivada
                return (qs.filter(is_active=True) | qs.filter(owner=user)).distinct()
            return qs.filter(is_active=True)
        return qs

    def get_serializer_class(self):
        if self.action == "mine":
            return StorePrivateSerializer
        if self.action == "list":
            return StoreListSerializer
        return super().get_serializer_class()

    def perform_create(self, serializer):
        from apps.legal.services import require_current_consent

        require_current_consent(self.request.user)
        serializer.save(owner=self.request.user)

    @action(detail=False, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def mine(self, request):
        stores = Store.objects.filter(owner=request.user).select_related("address")
        return Response(self.get_serializer(stores, many=True).data)


class SellerProfileView(APIView):
    """/api/sellers/<username>/ — perfil público de un vendedor."""

    permission_classes = [permissions.AllowAny]

    def get(self, request, username):
        user = get_object_or_404(User, username__iexact=username, is_active=True)
        return Response(SellerProfileSerializer(user, context={"request": request}).data)


class FavoritesView(APIView):
    """
    GET  /api/favorites/          mis tiendas y vendedores favoritos
    POST /api/favorites/toggle/   {store: <slug>} o {seller: <username>} → agrega o quita
    """

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        stores = annotate_listing(
            Store.objects.filter(favorited_by__user=request.user, is_active=True).select_related("address")
        )
        sellers = User.objects.filter(favorited_by__user=request.user, is_active=True)
        return Response(
            {
                "stores": StoreListSerializer(stores, many=True, context={"request": request}).data,
                "sellers": SellerProfileSerializer(sellers, many=True, context={"request": request}).data,
            }
        )


class FavoriteToggleView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        if request.data.get("store"):
            store = get_object_or_404(Store, slug=request.data["store"], is_active=True)
            if store.owner_id == request.user.id:
                return Response({"detail": "Es tu propia tienda."}, status=status.HTTP_400_BAD_REQUEST)
            fav, created = FavoriteStore.objects.get_or_create(user=request.user, store=store)
            count = store.favorited_by.count()
        elif request.data.get("seller"):
            seller = get_object_or_404(User, username__iexact=request.data["seller"], is_active=True)
            if seller.id == request.user.id:
                return Response({"detail": "No puedes agregarte a ti mismo."}, status=status.HTTP_400_BAD_REQUEST)
            fav, created = FavoriteSeller.objects.get_or_create(user=request.user, seller=seller)
            count = seller.favorited_by.count()
        else:
            return Response({"detail": "Indica la tienda o el vendedor."}, status=status.HTTP_400_BAD_REQUEST)
        if not created:
            fav.delete()
            count -= 1
        return Response({"is_favorite": created, "favorites_count": count})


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
