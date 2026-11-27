from django.db.models import Avg, Count, Q
from rest_framework import serializers

from apps.accounts.models import Address
from apps.accounts.serializers import AddressSerializer, PublicAddressSerializer, PublicUserSerializer
from apps.common.utils import map_point, whatsapp_number

from .models import FavoriteSeller, FavoriteStore, Store


class StoreMiniSerializer(serializers.ModelSerializer):
    """Versión corta para tarjetas de piezas y listas."""

    class Meta:
        model = Store
        fields = ["id", "name", "slug", "logo", "is_verified", "is_official"]


def rating_summary(reviews_qs):
    """Promedio, total y distribución 1–5 estrellas."""
    data = reviews_qs.aggregate(avg=Avg("rating"), count=Count("id"))
    dist = {str(n): 0 for n in range(1, 6)}
    for row in reviews_qs.values("rating").annotate(total=Count("id")):
        dist[str(row["rating"])] = row["total"]
    return {"avg": round(data["avg"], 1) if data["avg"] else None, "count": data["count"], "distribution": dist}


def store_rating(store):
    from apps.reviews.models import Review

    return rating_summary(Review.objects.filter(part__store=store, is_visible=True))


def _is_favorite(request, **lookup):
    return bool(request and request.user.is_authenticated and lookup and _fav_exists(request.user, **lookup))


def _fav_exists(user, store=None, seller=None):
    if store is not None:
        return FavoriteStore.objects.filter(user=user, store=store).exists()
    return FavoriteSeller.objects.filter(user=user, seller=seller).exists()


class StoreSerializer(serializers.ModelSerializer):
    owner = PublicUserSerializer(read_only=True)
    location = PublicAddressSerializer(source="address", read_only=True)
    address = serializers.PrimaryKeyRelatedField(
        queryset=Address.objects.none(), required=False, allow_null=True, write_only=True
    )
    parts_count = serializers.SerializerMethodField()
    sales_completed = serializers.SerializerMethodField()
    favorites_count = serializers.SerializerMethodField()
    rating = serializers.SerializerMethodField()
    is_owner = serializers.SerializerMethodField()
    is_favorite = serializers.SerializerMethodField()
    map_point = serializers.SerializerMethodField()
    whatsapp_link = serializers.SerializerMethodField()
    plan_badge = serializers.SerializerMethodField()
    champions = serializers.SerializerMethodField()

    def get_champions(self, obj):
        from apps.team.serializers import ChampionSerializer

        members = obj.members.filter(status="activo", is_champion=True, user__is_active=True).select_related("user")
        return ChampionSerializer(members, many=True, context=self.context).data

    class Meta:
        model = Store
        fields = [
            "champions", "id", "name", "slug", "description", "logo", "banner", "phone", "whatsapp", "email",
            "address", "location", "owner", "is_verified", "is_official", "is_active",
            "parts_count", "sales_completed", "favorites_count", "rating", "is_owner", "is_favorite",
            "map_point", "whatsapp_link", "plan_badge", "accepts_online_payment", "created_at",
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

    def get_sales_completed(self, obj):
        return obj.orders.filter(status="entregada").count()

    def get_favorites_count(self, obj):
        return obj.favorited_by.count()

    def get_rating(self, obj):
        return store_rating(obj)

    def get_is_owner(self, obj):
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and obj.owner_id == request.user.id)

    def get_is_favorite(self, obj):
        return _is_favorite(self.context.get("request"), store=obj)

    def get_map_point(self, obj):
        return map_point(obj.address, exact=True)

    def get_whatsapp_link(self, obj):
        number = whatsapp_number(obj.whatsapp)
        return f"https://wa.me/{number}" if number else None

    def get_plan_badge(self, obj):
        from apps.billing.services import badge_for

        return badge_for(obj.owner)

    def validate_logo(self, value):
        from apps.common.utils import optimize_image

        return optimize_image(value, max_side=512) if value else value

    def validate_banner(self, value):
        from apps.common.utils import optimize_image

        return optimize_image(value, max_side=1800) if value else value

    def validate(self, attrs):
        from apps.billing.services import can_add_store, get_plan

        request = self.context["request"]
        if self.instance is None and not can_add_store(request.user):
            plan = get_plan(request.user)
            raise serializers.ValidationError(
                f"Tu plan {plan.name} permite {plan.max_stores} tienda(s) activa(s). Mejora tu plan para abrir más."
            )
        return attrs


class StoreListSerializer(serializers.ModelSerializer):
    """Para el directorio de tiendas y el mapa."""

    location = PublicAddressSerializer(source="address", read_only=True)
    map_point = serializers.SerializerMethodField()
    parts_count = serializers.IntegerField(read_only=True)
    rating_avg = serializers.FloatField(read_only=True)
    rating_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Store
        fields = [
            "id", "name", "slug", "logo", "banner", "description", "is_verified", "is_official",
            "location", "map_point", "parts_count", "rating_avg", "rating_count",
        ]

    def get_map_point(self, obj):
        return map_point(obj.address, exact=True)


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


def annotate_listing(qs):
    """Piezas activas y calificación para listas de tiendas (sin N+1)."""
    from django.db.models import OuterRef, Subquery

    from apps.reviews.models import Review

    reviews = Review.objects.filter(part__store=OuterRef("pk"), is_visible=True).values("part__store")
    return annotate_parts(qs).annotate(
        rating_avg=Subquery(reviews.annotate(a=Avg("rating")).values("a")[:1]),
        rating_count=Subquery(reviews.annotate(c=Count("id")).values("c")[:1]),
    )


class SellerProfileSerializer(PublicUserSerializer):
    """Perfil público de un vendedor."""

    rating = serializers.SerializerMethodField()
    parts_count = serializers.SerializerMethodField()
    sales_completed = serializers.SerializerMethodField()
    stores = serializers.SerializerMethodField()
    is_favorite = serializers.SerializerMethodField()
    whatsapp_link = serializers.SerializerMethodField()
    plan_badge = serializers.SerializerMethodField()
    favorites_count = serializers.SerializerMethodField()

    class Meta(PublicUserSerializer.Meta):
        fields = PublicUserSerializer.Meta.fields + [
            "rating", "parts_count", "sales_completed", "stores", "is_favorite", "whatsapp_link",
            "plan_badge", "favorites_count",
        ]

    def get_rating(self, obj):
        from apps.reviews.models import Review

        return rating_summary(Review.objects.filter(part__seller=obj, is_visible=True))

    def get_parts_count(self, obj):
        return obj.parts.filter(status="activa", stock__gt=0).count()

    def get_sales_completed(self, obj):
        return obj.sales.filter(status="entregada").count()

    def get_stores(self, obj):
        return StoreMiniSerializer(obj.stores.filter(is_active=True), many=True, context=self.context).data

    def get_is_favorite(self, obj):
        return _is_favorite(self.context.get("request"), seller=obj)

    def get_whatsapp_link(self, obj):
        number = whatsapp_number(obj.whatsapp)
        return f"https://wa.me/{number}" if number else None

    def get_plan_badge(self, obj):
        from apps.billing.services import badge_for

        return badge_for(obj)

    def get_favorites_count(self, obj):
        return obj.favorited_by.count()
