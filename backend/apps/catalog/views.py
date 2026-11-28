"""Vistas del catálogo: listado con filtros, detalle, publicar/editar y metadatos."""
from django.db.models import F, Q
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.constants import MX_STATES
from rest_framework.permissions import SAFE_METHODS, BasePermission


class PartEditPermission(BasePermission):
    """Lectura libre. Editar: vendedor, admin o empleado de la tienda con permiso de piezas."""

    message = "No tienes permiso para modificar esta pieza."

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if not user.is_authenticated:
            return False
        if user.is_admin_role or obj.seller_id == user.id:
            return True
        from apps.team.services import store_perm

        return bool(obj.store_id and store_perm(user, obj.store, "can_manage_parts"))

from .filters import PartFilter


def active_limit_error(user):
    """Mensaje si el usuario ya llegó al límite de piezas activas de su plan."""
    from apps.billing.services import can_add_active_part, get_plan

    if can_add_active_part(user):
        return None
    plan = get_plan(user)
    return (
        f"Tu plan {plan.name} permite {plan.max_active_parts} piezas activas. "
        "Pausa alguna o mejora tu plan para publicar más."
    )
from .models import Category, Make, Part, PartImage
from .serializers import (
    CategorySerializer,
    MakeSerializer,
    PartDetailSerializer,
    PartListSerializer,
    PartWriteSerializer,
)

PUBLIC_Q = (Q(store__isnull=True) | Q(store__is_active=True)) & Q(
    status=Part.Status.ACTIVE, stock__gt=0, seller__is_active=True
)


class CatalogMetaView(APIView):
    """Todo lo que el frontend necesita para formularios y filtros en una sola llamada."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        year = timezone.now().year + 1
        return Response(
            {
                "categories": CategorySerializer(Category.objects.all(), many=True).data,
                "makes": MakeSerializer(Make.objects.all(), many=True).data,
                "states": [s[0] for s in MX_STATES],
                "conditions": [{"value": v, "label": l} for v, l in Part.Condition.choices],
                "positions": [{"value": v, "label": l} for v, l in Part.Position.choices],
                "years": list(range(year, 1949, -1)),
                "ordering": [
                    {"value": "-created_at", "label": "Más recientes"},
                    {"value": "price", "label": "Precio: menor a mayor"},
                    {"value": "-price", "label": "Precio: mayor a menor"},
                    {"value": "-views_count", "label": "Más vistas"},
                ],
            }
        )


class PartViewSet(viewsets.ModelViewSet):
    """
    /api/parts/            GET lista pública (filtros) · POST publicar
    /api/parts/<id>/       GET detalle · PATCH editar · DELETE eliminar
    /api/parts/mine/       mis piezas (todas sus estados)
    /api/parts/<id>/status/           cambiar estado
    /api/parts/<id>/images/<img_id>/  borrar foto
    """

    permission_classes = [permissions.IsAuthenticatedOrReadOnly, PartEditPermission]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    filterset_class = PartFilter
    search_fields = []  # La búsqueda se hace con ?q= en PartFilter
    ordering_fields = ["created_at", "price", "views_count"]
    ordering = ["-created_at"]
    owner_field = "seller"

    def get_queryset(self):
        qs = Part.objects.with_listing_data()
        user = self.request.user
        if self.action == "list":
            return qs.filter(PUBLIC_Q)
        if not user.is_authenticated:
            return qs.filter(PUBLIC_Q) if self.action == "retrieve" else qs.none()
        from apps.team.services import stores_with_perm

        mine_q = Q(seller=user) | Q(store__in=stores_with_perm(user, "can_manage_parts"))
        if self.action == "mine":
            qs = qs.filter(mine_q)
            if self.request.query_params.get("needs_check"):
                # Piezas a las que les preguntamos si siguen disponibles o que se pausaron solas
                qs = qs.filter(Q(availability_asked_at__isnull=False, status="activa") | Q(auto_paused=True, status="pausada"))
            return qs
        if user.is_admin_role:
            return qs
        if self.action == "retrieve":
            return qs.filter(PUBLIC_Q | mine_q)
        # Edición/borrado: mis piezas o las de tiendas donde tengo permiso
        return qs.filter(mine_q)

    def get_serializer_class(self):
        if self.action in ("list", "mine"):
            return PartListSerializer
        if self.action == "retrieve":
            return PartDetailSerializer
        return PartWriteSerializer

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        # Orden por defecto: primero las piezas destacadas (pagadas o del plan)
        if self.action == "list" and not self.request.query_params.get("ordering"):
            # Con búsqueda: primero lo que coincide en el título, luego destacadas y recientes
            if "title_match" in queryset.query.annotations:
                queryset = queryset.order_by("-title_match", "-is_boosted", "-created_at")
            else:
                queryset = queryset.order_by("-is_boosted", "-created_at")
        return queryset

    def _detail(self, part):
        part = Part.objects.with_listing_data().get(pk=part.pk)
        return PartDetailSerializer(part, context=self.get_serializer_context()).data

    def create(self, request, *args, **kwargs):
        from apps.legal.services import require_current_consent

        require_current_consent(request.user)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        part = serializer.save()
        # Alertas de búsqueda y seguidores de la tienda/vendedor
        from apps.notifications import events

        events.part_published(part)
        return Response(self._detail(part), status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        part = serializer.save()
        return Response(self._detail(part))

    def retrieve(self, request, *args, **kwargs):
        part = self.get_object()
        if not (request.user.is_authenticated and part.seller_id == request.user.id):
            Part.objects.filter(pk=part.pk).update(views_count=F("views_count") + 1)
        return Response(PartDetailSerializer(part, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["post"], url_path="still-available")
    def still_available(self, request, pk=None):
        return _part_still_available(self, request, pk)

    @action(detail=False, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def mine(self, request):
        qs = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @action(detail=True, methods=["post"], url_path="status")
    def set_status(self, request, pk=None):
        part = self.get_object()
        new_status = request.data.get("status")
        if new_status not in Part.Status.values:
            return Response({"detail": "Estado inválido."}, status=status.HTTP_400_BAD_REQUEST)
        if new_status == Part.Status.ACTIVE and part.status != Part.Status.ACTIVE:
            limit_error = active_limit_error(part.seller)
            if limit_error:
                return Response({"detail": limit_error}, status=status.HTTP_400_BAD_REQUEST)
        part.status = new_status
        part.save(update_fields=["status", "updated_at"])
        return Response(self._detail(part))

    @action(detail=True, methods=["delete"], url_path=r"images/(?P<image_id>\d+)")
    def delete_image(self, request, pk=None, image_id=None):
        part = self.get_object()
        deleted, _ = PartImage.objects.filter(part=part, pk=image_id).delete()
        if not deleted:
            return Response({"detail": "Imagen no encontrada."}, status=status.HTTP_404_NOT_FOUND)
        return Response(self._detail(part))


def _part_still_available(view, request, pk=None):
    """POST /api/parts/<id>/still-available/ — reinicia los recordatorios y reactiva si se pausó sola."""
    from apps.orders.direct import can_register, confirm_available

    part = view.get_object()
    if not can_register(request.user, part):
        return Response({"detail": "Sin permiso."}, status=403)
    confirm_available(part)
    return Response({"status": part.status, "auto_paused": part.auto_paused})


class PartImportView(APIView):
    """
    GET  /api/parts/import/   plantilla CSV
    POST /api/parts/import/   multipart {file, store?, address?, preview?}  (planes con carga masiva)
    """

    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get_throttles(self):
        # La plantilla no cuenta para el límite de importaciones
        if self.request.method == "POST":
            self.throttle_scope = "import"
        return super().get_throttles()

    def get(self, request):
        from django.http import HttpResponse

        from .importer import template_csv

        response = HttpResponse(template_csv(), content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="plantilla-piezas-yonkeparts.csv"'
        return response

    def post(self, request):
        from apps.billing.services import get_plan
        from apps.legal.services import require_current_consent
        from apps.stores.models import Store

        from .importer import import_parts

        require_current_consent(request.user)
        uploaded = request.FILES.get("file")
        if not uploaded:
            return Response({"detail": "Sube un archivo .csv o .xlsx."}, status=400)
        if uploaded.size > 5 * 1024 * 1024:
            return Response({"detail": "El archivo debe pesar máximo 5 MB."}, status=400)
        store_id = request.data.get("store") or None
        owner = request.user
        if store_id:
            store = Store.objects.filter(pk=store_id).first()
            if store:
                owner = store.owner
        plan = get_plan(owner)
        if not plan.can_bulk_import and not owner.is_admin_role:
            return Response({"detail": f"La carga masiva está incluida en los planes Pro y Yonke. Tu plan es {plan.name}."}, status=402)
        try:
            result = import_parts(
                request, uploaded, store_id=store_id, address_id=request.data.get("address") or None,
                preview=str(request.data.get("preview", "")).lower() in ("1", "true"),
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(result)


class BundleViewSet(viewsets.ModelViewSet):
    """
    /api/bundles/            paquetes disponibles (?store=<slug>&seller=<usuario>)
    /api/bundles/mine/       mis paquetes (y los de tiendas donde publico piezas)
    POST/PATCH/DELETE        dueño, admin o empleado con permiso de piezas
    """

    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        from apps.team.services import stores_with_perm

        from .models import Bundle

        qs = Bundle.objects.select_related("store", "seller").prefetch_related("items__part__images", "items__part__make", "items__part__address")
        user = self.request.user
        if self.action == "list":
            qs = qs.filter(status=Bundle.Status.ACTIVE, seller__is_active=True)
            if self.request.query_params.get("store"):
                qs = qs.filter(store__slug=self.request.query_params["store"])
            if self.request.query_params.get("seller"):
                qs = qs.filter(seller__username=self.request.query_params["seller"])
            return qs
        if self.action == "retrieve" and self.request.method == "GET":
            return qs
        if not user.is_authenticated:
            return qs.none()
        if user.is_admin_role:
            return qs
        return qs.filter(Q(seller=user) | Q(store__in=stores_with_perm(user, "can_manage_parts")))

    def get_serializer_class(self):
        from .serializers import BundleSerializer, BundleWriteSerializer

        return BundleWriteSerializer if self.action in ("create", "update", "partial_update") else BundleSerializer

    def list(self, request, *args, **kwargs):
        # Solo se listan los paquetes que hoy se pueden surtir completos
        from .serializers import BundleSerializer

        items = [b for b in self.get_queryset()[:100] if b.available_quantity]
        return Response(BundleSerializer(items, many=True, context={"request": request}).data)

    @action(detail=False, methods=["get"])
    def mine(self, request):
        from .serializers import BundleSerializer

        return Response(BundleSerializer(self.get_queryset(), many=True, context={"request": request}).data)

    def create(self, request, *args, **kwargs):
        from apps.legal.services import require_current_consent

        from .serializers import BundleSerializer

        require_current_consent(request.user)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        bundle = serializer.save()
        return Response(BundleSerializer(bundle, context={"request": request}).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        from .serializers import BundleSerializer

        partial = kwargs.pop("partial", False)
        bundle = self.get_object()
        serializer = self.get_serializer(bundle, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        bundle = serializer.save()
        return Response(BundleSerializer(bundle, context={"request": request}).data)
