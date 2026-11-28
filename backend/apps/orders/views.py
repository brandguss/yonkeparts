"""Carrito, checkout, pago simulado y seguimiento de pedidos."""
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Part
from apps.common.permissions import IsAdminRole

from apps.legal.services import require_current_consent

from . import services
from .models import CartItem, Order, Payment
from .serializers import (
    DirectSaleSerializer,
    CartItemSerializer,
    OrderDetailSerializer,
    OrderListSerializer,
    PaymentSerializer,
)


def _error(exc):
    return Response({"detail": exc.message[0], "errors": exc.message}, status=status.HTTP_400_BAD_REQUEST)


# ---------------------------------------------------------------------------
# Carrito
# ---------------------------------------------------------------------------
class CartView(APIView):
    """GET carrito · POST agregar {part, quantity} · DELETE vaciar."""

    permission_classes = [permissions.IsAuthenticated]

    def _payload(self, request):
        items = (
            CartItem.objects.filter(user=request.user)
            .select_related("part", "part__store", "part__seller", "part__category", "part__make", "bundle", "bundle__store", "bundle__seller")
            .prefetch_related("part__images", "bundle__items__part__images")
        )
        data = CartItemSerializer(items, many=True, context={"request": request}).data
        total = sum(i.unit_price * i.quantity for i in items if i.product.is_purchasable)
        fee = services.protected_fee(total)
        return {
            "items": data, "count": sum(i.quantity for i in items), "total": str(total),
            "protected_fee": str(fee), "grand_total": str(total + fee),
        }

    def get(self, request):
        return Response(self._payload(request))

    def post(self, request):
        if request.data.get("bundle"):
            return self._add_bundle(request)
        part = get_object_or_404(Part, pk=request.data.get("part"))
        try:
            quantity = max(1, int(request.data.get("quantity", 1)))
        except (TypeError, ValueError):
            quantity = 1
        if part.seller_id == request.user.id:
            return Response({"detail": "No puedes agregar tus propias piezas al carrito."}, status=400)
        if not part.is_available:
            return Response({"detail": "Esta pieza no está disponible."}, status=400)
        if not part.online_payment:
            return Response(
                {"detail": "Este vendedor no acepta Pago protegido. Contáctalo por WhatsApp o teléfono para comprarla."},
                status=400,
            )
        item, created = CartItem.objects.get_or_create(user=request.user, part=part, defaults={"quantity": 0})
        item.quantity = min(item.quantity + quantity, part.stock)
        item.save()
        return Response(self._payload(request), status=status.HTTP_201_CREATED if created else 200)

    def _add_bundle(self, request):
        from apps.catalog.models import Bundle

        bundle = get_object_or_404(Bundle.objects.select_related("store", "seller"), pk=request.data.get("bundle"))
        try:
            quantity = max(1, int(request.data.get("quantity", 1)))
        except (TypeError, ValueError):
            quantity = 1
        if bundle.seller_id == request.user.id:
            return Response({"detail": "No puedes comprar tus propios paquetes."}, status=400)
        available = bundle.available_quantity
        if not available:
            return Response({"detail": "Este paquete no está disponible."}, status=400)
        if not bundle.online_payment:
            return Response({"detail": "Este vendedor no acepta Pago protegido. Contáctalo por WhatsApp o teléfono."}, status=400)
        item, created = CartItem.objects.get_or_create(user=request.user, bundle=bundle, defaults={"quantity": 0})
        item.quantity = min(item.quantity + quantity, available)
        item.save()
        return Response(self._payload(request), status=status.HTTP_201_CREATED if created else 200)

    def delete(self, request):
        CartItem.objects.filter(user=request.user).delete()
        return Response(self._payload(request))


class CartItemView(APIView):
    """PATCH cambiar cantidad · DELETE quitar del carrito."""

    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, pk):
        item = get_object_or_404(CartItem.objects.select_related("part", "bundle"), pk=pk, user=request.user)
        try:
            quantity = int(request.data.get("quantity", 1))
        except (TypeError, ValueError):
            return Response({"detail": "Cantidad inválida."}, status=400)
        item.quantity = max(1, min(quantity, item.max_quantity or 1))
        item.save()
        return Response(CartView()._payload(request))

    def delete(self, request, pk):
        CartItem.objects.filter(pk=pk, user=request.user).delete()
        return Response(CartView()._payload(request))


# ---------------------------------------------------------------------------
# Checkout y pago
# ---------------------------------------------------------------------------
class CheckoutView(APIView):
    """POST: crea pedidos desde el carrito y devuelve el pago pendiente."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        require_current_consent(request.user)
        try:
            payment = services.create_checkout(request.user)
        except services.OrderError as exc:
            return _error(exc)
        return Response(self._summary(request, payment), status=status.HTTP_201_CREATED)

    @staticmethod
    def _summary(request, payment):
        orders = Order.objects.filter(checkout_id=payment.checkout_id).prefetch_related("items")
        return {
            "payment": PaymentSerializer(payment).data,
            "orders": OrderListSerializer(orders, many=True, context={"request": request}).data,
        }


class CheckoutDetailView(APIView):
    """GET: resumen del checkout (página de confirmación / reintento)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, checkout_id):
        payment = get_object_or_404(Payment, checkout_id=checkout_id, buyer=request.user)
        return Response(CheckoutView._summary(request, payment))


class PayView(APIView):
    """POST {token, card_brand, card_last4, holder_name}: cobra con la pasarela."""

    permission_classes = [permissions.IsAuthenticated]
    throttle_scope = "payment"

    def post(self, request, checkout_id):
        require_current_consent(request.user)
        token = request.data.get("token", "")
        try:
            payment = services.process_payment(
                request.user,
                checkout_id,
                token,
                card_brand=str(request.data.get("card_brand", "")),
                card_last4=str(request.data.get("card_last4", "")),
                holder_name=str(request.data.get("holder_name", "")),
            )
        except services.OrderError as exc:
            return _error(exc)
        data = CheckoutView._summary(request, payment)
        code = status.HTTP_200_OK if payment.status == Payment.Status.APPROVED else status.HTTP_402_PAYMENT_REQUIRED
        return Response(data, status=code)


# ---------------------------------------------------------------------------
# Pedidos
# ---------------------------------------------------------------------------
class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    """
    /api/orders/                 mis compras
    /api/orders/sales/           mis ventas
    /api/orders/<code>/          detalle (comprador, vendedor o admin)
    /api/orders/<code>/advance/  vendedor avanza estado
    /api/orders/<code>/confirm-pickup/  vendedor confirma con el token del QR
    /api/orders/<code>/cancel/
    """

    permission_classes = [permissions.IsAuthenticated]
    lookup_field = "code"
    throttle_scope = None  # Las acciones de entrega usan el scope "pickup"
    filterset_fields = ["status"]
    ordering = ["-created_at"]

    def get_queryset(self):
        user = self.request.user
        qs = Order.objects.select_related("buyer", "seller", "store").prefetch_related("items", "events")
        if self.action == "list":
            return qs.filter(buyer=user).exclude(status=Order.Status.CANCELLED, paid_at__isnull=True)
        if self.action == "sales":
            return qs.filter(seller=user).exclude(status=Order.Status.PENDING).exclude(
                status=Order.Status.CANCELLED, paid_at__isnull=True
            )
        if self.action == "team":
            from apps.team.services import stores_with_perm

            qs = qs.filter(store__in=stores_with_perm(user, "can_manage_orders")).exclude(status=Order.Status.PENDING).exclude(
                status=Order.Status.CANCELLED, paid_at__isnull=True
            )
            store = self.request.query_params.get("store")
            scope = self.request.query_params.get("scope")
            if store:
                qs = qs.filter(store__slug=store)
            if scope == "mine":
                qs = qs.filter(assigned_to=user)
            elif scope == "unassigned":
                qs = qs.filter(assigned_to__isnull=True, status__in=services.OPEN_STATUSES)
            return qs.select_related("assigned_to")
        if user.is_admin_role:
            return qs
        from apps.team.services import stores_with_perm

        return qs.filter(
            Q(buyer=user) | Q(seller=user) | Q(store__in=stores_with_perm(user, "can_manage_orders"), paid_at__isnull=False)
        )

    def get_serializer_class(self):
        return OrderListSerializer if self.action in ("list", "sales", "team") else OrderDetailSerializer

    @action(detail=False, methods=["get"])
    def team(self, request):
        """/api/orders/team/?store=<slug>&scope=mine|unassigned&status=  — pedidos de las tiendas donde trabajo."""
        qs = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @action(detail=True, methods=["post"])
    def assign(self, request, code=None):
        """POST {user: <id> | null | "me"}"""
        from django.contrib.auth import get_user_model

        target = request.data.get("user")
        if target == "me":
            assignee = request.user
        elif target in (None, "", "null"):
            assignee = None
        else:
            assignee = get_user_model().objects.filter(pk=target).first()
            if assignee is None:
                return Response({"detail": "Usuario no encontrado."}, status=400)
        return self._run(request, services.assign_order, assignee)

    @action(detail=True, methods=["get"])
    def assignees(self, request, code=None):
        """Personas a las que se puede asignar este pedido."""
        from apps.team.services import order_assignees

        order = self.get_object()
        if not services.can_manage(order, request.user):
            return Response({"detail": "Sin permiso."}, status=403)
        return Response([{"id": u.id, "username": u.username, "name": u.first_name or u.username} for u in order_assignees(order)])

    @action(detail=False, methods=["get"])
    def sales(self, request):
        qs = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    def _run(self, request, func, *args):
        order = self.get_object()
        try:
            func(order, request.user, *args)
        except services.OrderError as exc:
            return _error(exc)
        order = self.get_queryset().get(pk=order.pk)
        return Response(OrderDetailSerializer(order, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def advance(self, request, code=None):
        return self._run(request, services.advance_order)

    @action(detail=True, methods=["post"], url_path="confirm-pickup", throttle_scope="pickup")
    def confirm_pickup(self, request, code=None):
        return self._run(
            request, services.confirm_pickup, request.data.get("token", ""), str(request.data.get("pickup_code", ""))
        )

    @action(detail=False, methods=["post"], url_path="pickup-by-code", throttle_scope="pickup")
    def pickup_by_code(self, request):
        """POST {pickup_code}: entrega sin escanear, solo con el código que dicta el comprador."""
        try:
            order = services.confirm_pickup_by_code(request.user, str(request.data.get("pickup_code", "")))
        except services.OrderError as exc:
            return _error(exc)
        order = Order.objects.prefetch_related("items", "events").get(pk=order.pk)
        return Response(OrderDetailSerializer(order, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, code=None):
        return self._run(request, services.cancel_order, str(request.data.get("reason", "")))


class AdminOrderViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """/api/panel/orders/ — todos los pedidos (solo admin)."""

    serializer_class = OrderListSerializer
    permission_classes = [IsAdminRole]
    filterset_fields = ["status"]
    search_fields = ["code", "buyer__username", "seller__username"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return Order.objects.select_related("buyer", "seller", "store").prefetch_related("items")


class DirectSaleViewSet(viewsets.GenericViewSet):
    """
    Ventas por fuera (trato directo):
      GET  /api/direct-sales/?store=<slug>     las que registré o de tiendas donde atiendo
      POST /api/direct-sales/                  {part | bundle, quantity, unit_price?, buyer?, note?}
      POST /api/direct-sales/<id>/undo/        deshacer (48 h)
      GET  /api/direct-sales/to-confirm/       comprador: por confirmar y confirmadas recientes
      POST /api/direct-sales/<id>/respond/     comprador: {accept: true|false}
    """

    serializer_class = DirectSaleSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        from apps.team.services import stores_with_perm

        from .models import DirectSale

        user = self.request.user
        qs = DirectSale.objects.select_related("seller", "store", "buyer", "created_by", "part", "bundle")
        if user.is_admin_role:
            return qs
        return qs.filter(
            Q(seller=user) | Q(created_by=user)
            | Q(store__in=stores_with_perm(user, "can_manage_parts")) | Q(store__in=stores_with_perm(user, "can_manage_orders"))
        ).distinct()

    def list(self, request):
        qs = self.get_queryset()
        if request.query_params.get("store"):
            qs = qs.filter(store__slug=request.query_params["store"])
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    def create(self, request):
        from apps.catalog.models import Bundle, Part

        from .direct import DirectSaleError, record_direct_sale

        part = bundle = None
        if request.data.get("bundle"):
            bundle = get_object_or_404(Bundle.objects.select_related("store", "seller"), pk=request.data["bundle"])
        else:
            part = get_object_or_404(Part.objects.select_related("store", "seller"), pk=request.data.get("part"))
        try:
            sale = record_direct_sale(
                request.user, part=part, bundle=bundle, quantity=request.data.get("quantity", 1),
                unit_price=request.data.get("unit_price"), buyer_login=request.data.get("buyer", ""), note=request.data.get("note", ""),
            )
        except DirectSaleError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(self.get_serializer(sale).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def undo(self, request, pk=None):
        from .direct import DirectSaleError, undo_direct_sale

        sale = get_object_or_404(self.get_queryset(), pk=pk)
        try:
            undo_direct_sale(request.user, sale)
        except DirectSaleError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(self.get_serializer(sale).data)

    @action(detail=False, methods=["get"], url_path="to-confirm")
    def to_confirm(self, request):
        from datetime import timedelta

        from django.utils import timezone

        from .models import DirectSale

        qs = DirectSale.objects.filter(buyer=request.user, undone_at__isnull=True).filter(
            Q(buyer_status=DirectSale.BuyerStatus.PENDING)
            | Q(buyer_status=DirectSale.BuyerStatus.CONFIRMED, buyer_responded_at__gte=timezone.now() - timedelta(days=60))
        ).select_related("seller", "store", "part", "bundle")
        return Response(self.get_serializer(qs[:20], many=True).data)

    @action(detail=True, methods=["post"])
    def respond(self, request, pk=None):
        from .direct import DirectSaleError, respond_direct_sale
        from .models import DirectSale

        sale = get_object_or_404(DirectSale, pk=pk, buyer=request.user)
        try:
            respond_direct_sale(request.user, sale, request.data.get("accept") is True)
        except DirectSaleError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(self.get_serializer(sale).data)
