from urllib.parse import quote

from django.conf import settings
from rest_framework import serializers

from apps.common.utils import whatsapp_number

from .models import PartRequest, RequestResponse


def _abs(request, field):
    if not field:
        return None
    url = field.url
    return request.build_absolute_uri(url) if request and url.startswith("/") else url


class ResponseSerializer(serializers.ModelSerializer):
    """Lo que ve el comprador de cada respuesta (con WhatsApp y llamada al vendedor)."""

    seller_name = serializers.SerializerMethodField()
    seller_username = serializers.CharField(source="seller.username", read_only=True)
    store_slug = serializers.CharField(source="store.slug", read_only=True, default=None)
    is_verified = serializers.BooleanField(source="seller.is_verified", read_only=True)
    condition_label = serializers.SerializerMethodField()
    part_title = serializers.CharField(source="part.title", read_only=True, default=None)
    whatsapp_link = serializers.SerializerMethodField()
    phone = serializers.SerializerMethodField()
    is_chosen = serializers.SerializerMethodField()

    class Meta:
        model = RequestResponse
        fields = [
            "id", "seller_name", "seller_username", "store_slug", "is_verified", "price", "condition", "condition_label",
            "message", "part", "part_title", "whatsapp_link", "phone", "is_chosen", "created_at",
        ]

    def get_seller_name(self, obj):
        return obj.store.name if obj.store_id else obj.seller.username

    def get_condition_label(self, obj):
        from apps.catalog.models import Part

        return Part.Condition(obj.condition).label if obj.condition in Part.Condition.values else obj.condition

    def get_whatsapp_link(self, obj):
        number = whatsapp_number((obj.store.whatsapp if obj.store_id else "") or obj.seller.whatsapp)
        if not number:
            return None
        text = (f"Hola, vi tu respuesta en YonkeParts a mi búsqueda «{obj.request.title}» "
                f"(${obj.price:,.0f}). ¿Todavía la tienes?")
        return f"https://wa.me/{number}?text={quote(text)}"

    def get_phone(self, obj):
        return (obj.store.phone if obj.store_id else "") or obj.seller.phone or None

    def get_is_chosen(self, obj):
        return obj.request.chosen_id == obj.id


class PartRequestSerializer(serializers.ModelSerializer):
    """Solicitud vista por el comprador (con respuestas) o por el vendedor (sin datos del comprador)."""

    make_name = serializers.CharField(source="make.name", read_only=True, default=None)
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)
    vehicle_label = serializers.CharField(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    image = serializers.SerializerMethodField()
    is_open = serializers.BooleanField(read_only=True)
    responses_count = serializers.SerializerMethodField()
    buyer_name = serializers.SerializerMethodField()

    class Meta:
        model = PartRequest
        fields = [
            "id", "title", "make", "make_name", "vehicle_model", "year", "vehicle_label", "category", "category_name",
            "details", "image", "state", "city", "status", "status_label", "is_open", "expires_at", "created_at",
            "responses_count", "notified_sellers", "buyer_name",
        ]

    def get_image(self, obj):
        return _abs(self.context.get("request"), obj.image)

    def get_responses_count(self, obj):
        value = getattr(obj, "responses_total", None)
        return value if value is not None else obj.responses.count()

    def get_buyer_name(self, obj):
        # Al vendedor solo se le muestra el nombre de pila (sin teléfono ni correo)
        return obj.buyer.first_name or obj.buyer.username


class BuyerRequestSerializer(PartRequestSerializer):
    responses = serializers.SerializerMethodField()

    class Meta(PartRequestSerializer.Meta):
        fields = PartRequestSerializer.Meta.fields + ["responses"]

    def get_responses(self, obj):
        qs = obj.responses.select_related("seller", "store", "part", "request")
        return ResponseSerializer(qs, many=True, context=self.context).data


class SellerRequestSerializer(PartRequestSerializer):
    """En la bandeja del vendedor: su propia respuesta, si ya contestó."""

    my_response = serializers.SerializerMethodField()

    class Meta(PartRequestSerializer.Meta):
        fields = PartRequestSerializer.Meta.fields + ["my_response"]

    def get_my_response(self, obj):
        user = self.context["request"].user
        r = next((x for x in obj.responses.all() if x.seller_id == user.id), None)
        if not r:
            return None
        return {"id": r.id, "price": str(r.price), "message": r.message, "is_chosen": obj.chosen_id == r.id}
