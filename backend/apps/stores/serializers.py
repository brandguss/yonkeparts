from django.conf import settings
from django.db.models import Avg, Count, Q
from rest_framework import serializers

from apps.accounts.models import Address
from apps.accounts.serializers import AddressSerializer, PublicAddressSerializer, PublicUserSerializer

from .models import Store


class StoreMiniSerializer(serializers.ModelSerializer):
    """Versión corta para tarjetas de piezas."""

    class Meta:
        model = Store
        fields = ["id", "name", "slug", "logo", "is_verified", "is_official"]


def store_rating(store):
    """Promedio de estrellas de las reseñas visibles de las piezas de la tienda."""
    from apps.reviews.models import Review

    data = Review.objects.filter(part__store=store, is_visible=True).aggregate(
        avg=Avg("rating"), count=Count("id")
    )
    return {"avg": round(data["avg"], 1) if data["avg"] else None, "count": data["count"]}


class StoreSerializer(serializers.ModelSerializer):
    owner = PublicUserSerializer(read_only=True)
    location = PublicAddressSerializer(source="address", read_only=True)
    address = serializers.PrimaryKeyRelatedField(
        queryset=Address.objects.none(), required=False, allow_null=True, write_only=True
    )
    parts_count = serializers.SerializerMethodField()
    rating = serializers.SerializerMethodField()
    is_owner = serializers.SerializerMethodField()

    class Meta:
        model = Store
        fields = [
            "id", "name", "slug", "description", "logo", "banner", "phone", "whatsapp", "email",
            "address", "location", "owner", "is_verified", "is_official", "is_active",
            "parts_count", "rating", "is_owner", "created_at",
        ]
        read_only_fields = ["slug", "is_verified", "is_official", "is_active", "created_at"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            owner = self.instance.owner if isinstance(self.instance, Store) else request.user
            self.fields["address"].queryset = Address.objects.filter(user=owner)

    def get_parts_count(self, obj):
        return obj.parts.filter(status="activa", stock__gt=0).count()

    def get_rating(self, obj):
        return store_rating(obj)

    def get_is_owner(self, obj):
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and obj.owner_id == request.user.id)

    def validate(self, attrs):
        request = self.context["request"]
        if self.instance is None:
            limit = settings.YP["MAX_STORES_PER_USER"]
            if request.user.stores.filter(is_active=True).count() >= limit and not request.user.is_admin_role:
                raise serializers.ValidationError(f"Puedes tener máximo {limit} tiendas activas.")
        return attrs


class StorePrivateSerializer(StoreSerializer):
    """Para el panel del dueño: incluye la dirección completa."""

    address_detail = AddressSerializer(source="address", read_only=True)

    class Meta(StoreSerializer.Meta):
        fields = StoreSerializer.Meta.fields + ["address_detail"]


class AdminStoreSerializer(serializers.ModelSerializer):
    owner_username = serializers.CharField(source="owner.username", read_only=True)
    parts_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Store
        fields = [
            "id", "name", "slug", "owner_username", "is_verified", "is_official", "is_active",
            "parts_count", "created_at",
        ]
        read_only_fields = ["id", "name", "slug", "owner_username", "parts_count", "created_at"]


def annotate_parts(qs):
    return qs.annotate(parts_count=Count("parts", filter=Q(parts__status="activa"), distinct=True))
