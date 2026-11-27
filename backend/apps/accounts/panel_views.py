"""Panel admin: gestión de usuarios/roles y estadísticas generales."""
from django.contrib.auth import get_user_model
from django.db.models import Count, Q, Sum
from rest_framework import mixins, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsModeratorOrAdmin, ModeratorReadAdminWrite

from .serializers import AdminUserSerializer

User = get_user_model()


class AdminUserViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet
):
    """Lista de usuarios. Moderadores consultan; solo admins cambian rol/verificado/activo."""

    serializer_class = AdminUserSerializer
    permission_classes = [ModeratorReadAdminWrite]
    filterset_fields = ["role", "is_active", "is_verified"]
    search_fields = ["username", "email", "first_name", "last_name"]
    ordering_fields = ["date_joined", "username", "last_login"]
    ordering = ["-date_joined"]

    def get_queryset(self):
        return User.objects.annotate(
            parts_count=Count("parts", distinct=True),
            stores_count=Count("stores", distinct=True),
        )

    def update(self, request, *args, **kwargs):
        target = self.get_object()
        if target == request.user and ("role" in request.data or "is_active" in request.data):
            return Response(
                {"detail": "No puedes cambiar tu propio rol ni suspender tu cuenta."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if target.is_superuser and not request.user.is_superuser:
            return Response(
                {"detail": "Solo un superusuario puede modificar a otro superusuario."},
                status=status.HTTP_403_FORBIDDEN,
            )
        kwargs["partial"] = True
        return super().update(request, *args, **kwargs)


class AdminStatsView(APIView):
    """Números rápidos para el dashboard del administrador."""

    permission_classes = [IsModeratorOrAdmin]

    def get(self, request):
        from apps.catalog.models import Part
        from apps.orders.models import Order
        from apps.reviews.models import Report
        from apps.stores.models import Store
        from apps.vehicles.models import VehicleListing

        paid_statuses = Order.PAID_STATUSES
        orders = Order.objects.filter(status__in=paid_statuses)
        return Response(
            {
                "users": User.objects.count(),
                "users_active": User.objects.filter(is_active=True).count(),
                "stores": Store.objects.filter(is_active=True).count(),
                "parts_active": Part.objects.filter(status=Part.Status.ACTIVE).count(),
                "vehicles_active": VehicleListing.objects.filter(status="activa").count(),
                "orders_paid": orders.count(),
                "orders_in_progress": orders.filter(
                    status__in=[Order.Status.PAID, Order.Status.PREPARING, Order.Status.READY]
                ).count(),
                "revenue": orders.aggregate(total=Sum("total"))["total"] or 0,
                "reports_open": Report.objects.filter(
                    Q(status=Report.Status.OPEN) | Q(status=Report.Status.IN_REVIEW)
                ).count(),
            }
        )
