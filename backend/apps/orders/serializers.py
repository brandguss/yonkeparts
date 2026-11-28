from urllib.parse import quote

from django.core.files.storage import default_storage
from rest_framework import serializers

from apps.catalog.serializers import PartListSerializer
from apps.common.utils import whatsapp_number

from .models import CartItem, Order, OrderEvent, OrderItem, Payment, DirectSale
from .qr import qr_data_url
from .services import allowed_actions


class CartItemSerializer(serializers.ModelSerializer):
    part = PartListSerializer(read_only=True)
    bundle = serializers.SerializerMethodField()
    subtotal = serializers.SerializerMethodField()
    available = serializers.SerializerMethodField()
    max_quantity = serializers.IntegerField(read_only=True)

    class Meta:
        model = CartItem
        fields = ["id", "part", "bundle", "quantity", "max_quantity", "subtotal", "available", "added_at"]

    def get_bundle(self, obj):
        if not obj.bundle_id:
            return None
        from apps.catalog.serializers import BundleSerializer

        return BundleSerializer(obj.bundle, context=self.context).data

    def get_subtotal(self, obj):
        return str(obj.unit_price * obj.quantity)

    def get_available(self, obj):
        return obj.product.is_purchasable and obj.quantity <= obj.max_quantity


class OrderItemSerializer(serializers.ModelSerializer):
    # Paquetes: piezas incluidas (copia al momento de comprar)
    components = serializers.JSONField(read_only=True)

    image = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = [
            "id", "part", "title", "image", "unit_price", "discount_percent", "final_unit_price",
            "quantity", "line_total", "bundle", "components",
        ]

    def get_image(self, obj):
        if not obj.image_path:
            return None
        url = default_storage.url(obj.image_path)
        request = self.context.get("request")
        return request.build_absolute_uri(url) if request and url.startswith("/") else url


class OrderEventSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = OrderEvent
        fields = ["status", "status_label", "note", "created_at"]


class PaymentSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "checkout_id", "amount", "fee_total", "status", "status_label", "provider", "provider_reference",
            "card_brand", "card_last4", "failure_reason", "attempts", "paid_at", "created_at",
        ]


class OrderListSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    buyer_username = serializers.CharField(source="buyer.username", read_only=True)
    seller_username = serializers.CharField(source="seller.username", read_only=True)
    seller_id = serializers.IntegerField(read_only=True)
    assigned_to_username = serializers.CharField(source="assigned_to.username", read_only=True, default=None)
    store_slug = serializers.CharField(source="store.slug", read_only=True, default=None)
    store_name = serializers.CharField(source="store.name", read_only=True, default=None)
    items_count = serializers.SerializerMethodField()
    first_item = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "code", "checkout_id", "status", "status_label", "buyer_username", "seller_username", "seller_id",
            "assigned_to_username", "assigned_at", "store_slug",
            "store_name", "total", "items_count", "first_item", "created_at", "paid_at",
        ]

    def get_items_count(self, obj):
        return sum(i.quantity for i in obj.items.all())

    def get_first_item(self, obj):
        item = next(iter(obj.items.all()), None)
        return OrderItemSerializer(item, context=self.context).data if item else None


class OrderDetailSerializer(OrderListSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    events = OrderEventSerializer(many=True, read_only=True)
    payment = serializers.SerializerMethodField()
    pickup_address = serializers.SerializerMethodField()
    qr = serializers.SerializerMethodField()
    viewer_role = serializers.SerializerMethodField()
    actions = serializers.SerializerMethodField()
    store_phone = serializers.CharField(source="store.phone", read_only=True, default="")
    seller_phone = serializers.CharField(source="seller.phone", read_only=True, default="")
    commission = serializers.SerializerMethodField()
    contact_whatsapp = serializers.SerializerMethodField()

    class Meta(OrderListSerializer.Meta):
        fields = OrderListSerializer.Meta.fields + [
            "items", "events", "payment", "subtotal", "discount_total", "pickup_address", "qr",
            "viewer_role", "actions", "store_phone", "seller_phone", "preparing_at", "ready_at",
            "delivered_at", "cancelled_at", "cancel_reason", "commission", "contact_whatsapp",
        ]

    def _user(self):
        return self.context["request"].user

    def get_payment(self, obj):
        payment = Payment.objects.filter(checkout_id=obj.checkout_id).first()
        return PaymentSerializer(payment).data if payment else None

    def get_pickup_address(self, obj):
        # La dirección exacta solo se revela cuando el pedido ya está pagado
        if obj.status in Order.PAID_STATUSES or obj.seller_id == self._user().id:
            return obj.pickup_address
        return None

    def get_qr(self, obj):
        # El QR y el código solo existen cuando la pieza está lista y solo los ve el comprador
        if obj.status == Order.Status.READY and obj.buyer_id == self._user().id:
            return {"image": qr_data_url(obj.pickup_url), "url": obj.pickup_url, "code": obj.pickup_code}
        return None

    def get_commission(self, obj):
        # Solo dueño, admin o empleado con privilegio de finanzas ven comisión y ganancia
        from .services import can_see_finances

        if not can_see_finances(obj, self._user()):
            return None
        return {"percent": obj.commission_percent, "amount": obj.commission_amount, "payout": obj.seller_payout}

    def get_contact_whatsapp(self, obj):
        """WhatsApp de la otra parte del pedido, con el folio en el mensaje."""
        user = self._user()
        if obj.status not in Order.PAID_STATUSES:
            return None
        if obj.buyer_id == user.id:
            raw = (obj.store.whatsapp if obj.store else "") or obj.seller.whatsapp or obj.seller.phone
            text = f"Hola, te escribo por mi pedido {obj.code} de YonkeParts."
        else:
            raw = obj.buyer.whatsapp or obj.buyer.phone
            text = f"Hola, te escribo de YonkeParts por tu pedido {obj.code}."
        number = whatsapp_number(raw)
        return f"https://wa.me/{number}?text={quote(text)}" if number else None

    def get_viewer_role(self, obj):
        user = self._user()
        if obj.buyer_id == user.id:
            return "buyer"
        if obj.seller_id == user.id:
            return "seller"
        return "admin" if user.is_admin_role else "staff"

    def get_actions(self, obj):
        return allowed_actions(obj, self._user())


class DirectSaleSerializer(serializers.ModelSerializer):
    seller_username = serializers.CharField(source="seller.username", read_only=True)
    store_name = serializers.CharField(source="store.name", read_only=True, default=None)
    buyer_username = serializers.CharField(source="buyer.username", read_only=True, default=None)
    created_by_username = serializers.CharField(source="created_by.username", read_only=True, default=None)
    buyer_status_label = serializers.CharField(source="get_buyer_status_display", read_only=True)
    total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    can_undo = serializers.BooleanField(read_only=True)
    image = serializers.SerializerMethodField()
    # Para calificar: piezas incluidas (una si es pieza suelta, varias si es paquete)
    parts = serializers.SerializerMethodField()

    class Meta:
        model = DirectSale
        fields = [
            "id", "title", "quantity", "unit_price", "total", "part", "bundle", "store_name", "seller_username",
            "buyer_username", "buyer_status", "buyer_status_label", "note", "created_by_username", "created_at",
            "undone_at", "can_undo", "image", "parts",
        ]

    def get_image(self, obj):
        image = None
        if obj.part_id:
            image = obj.part.main_image
        elif obj.bundle_id:
            image = obj.bundle.main_image
        if not image:
            return None
        request = self.context.get("request")
        url = image.image.url
        return request.build_absolute_uri(url) if request and url.startswith("/") else url

    def get_parts(self, obj):
        from apps.catalog.models import Part

        ids = [m["part"] for m in obj.stock_moves]
        return [{"id": p.id, "title": p.title} for p in Part.objects.filter(id__in=ids)]
