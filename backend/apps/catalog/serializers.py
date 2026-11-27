"""Serializadores del catálogo de autopartes."""
from django.conf import settings
from django.db.models import Avg, Count
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import Address
from apps.accounts.serializers import PublicAddressSerializer, PublicUserSerializer
from apps.common.utils import optimize_image
from apps.stores.models import Store
from apps.stores.serializers import StoreMiniSerializer

from .models import Category, Make, Part, PartImage


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug", "icon"]


class MakeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Make
        fields = ["id", "name", "slug"]


class PartImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = PartImage
        fields = ["id", "image", "order"]


class OfferInfoMixin(serializers.Serializer):
    """Campos de precio final y oferta activa."""

    final_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    offer = serializers.SerializerMethodField()

    def get_offer(self, obj):
        offer = obj.best_offer
        if not offer:
            return None
        return {
            "id": offer.id,
            "discount_percent": offer.discount_percent,
            "title": offer.title,
            "ends_at": offer.ends_at,
            "is_featured": offer.is_featured,
        }


class PartListSerializer(OfferInfoMixin, serializers.ModelSerializer):
    """Tarjeta de pieza en catálogo/búsqueda."""

    category = serializers.CharField(source="category.name", read_only=True)
    make = serializers.CharField(source="make.name", read_only=True, default=None)
    condition_label = serializers.CharField(source="get_condition_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    main_image = serializers.SerializerMethodField()
    store = StoreMiniSerializer(read_only=True)
    seller_username = serializers.CharField(source="seller.username", read_only=True)
    seller_verified = serializers.BooleanField(source="seller.is_verified", read_only=True)
    rating_avg = serializers.SerializerMethodField()
    rating_count = serializers.SerializerMethodField()

    class Meta:
        model = Part
        fields = [
            "id", "title", "price", "final_price", "offer", "condition", "condition_label",
            "status", "status_label", "category", "make", "vehicle_model", "year_from", "year_to",
            "location_state", "location_city", "main_image", "store", "seller_username",
            "seller_verified", "rating_avg", "rating_count", "stock", "views_count", "created_at",
        ]

    def get_main_image(self, obj):
        img = obj.main_image
        if not img:
            return None
        request = self.context.get("request")
        url = img.image.url
        return request.build_absolute_uri(url) if request and url.startswith("/") else url

    def get_rating_avg(self, obj):
        value = getattr(obj, "rating_avg", None)
        return round(float(value), 1) if value is not None else None

    def get_rating_count(self, obj):
        return getattr(obj, "rating_count", None) or 0


class PartDetailSerializer(PartListSerializer):
    """Página independiente de la pieza."""

    category = CategorySerializer(read_only=True)
    make = MakeSerializer(read_only=True)
    images = PartImageSerializer(many=True, read_only=True)
    seller = PublicUserSerializer(read_only=True)
    seller_rating = serializers.SerializerMethodField()
    location = PublicAddressSerializer(source="address", read_only=True)
    position_label = serializers.CharField(source="get_position_display", read_only=True)
    is_owner = serializers.SerializerMethodField()
    address_id = serializers.IntegerField(read_only=True)
    store_id = serializers.IntegerField(read_only=True)

    class Meta(PartListSerializer.Meta):
        fields = PartListSerializer.Meta.fields + [
            "description", "engine", "part_number", "position", "position_label", "images",
            "seller", "seller_rating", "location", "is_owner", "address_id", "store_id", "updated_at",
        ]

    def get_seller_rating(self, obj):
        from apps.reviews.models import Review

        data = Review.objects.filter(part__seller=obj.seller, is_visible=True).aggregate(
            avg=Avg("rating"), count=Count("id")
        )
        return {"avg": round(data["avg"], 1) if data["avg"] else None, "count": data["count"]}

    def get_is_owner(self, obj):
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and obj.seller_id == request.user.id)


class PartWriteSerializer(serializers.ModelSerializer):
    """Alta/edición de piezas (multipart con fotos en `uploaded_images`)."""

    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.all())
    make = serializers.PrimaryKeyRelatedField(queryset=Make.objects.all(), required=False, allow_null=True)
    store = serializers.PrimaryKeyRelatedField(queryset=Store.objects.none(), required=False, allow_null=True)
    address = serializers.PrimaryKeyRelatedField(
        queryset=Address.objects.none(), required=False, allow_null=True
    )
    uploaded_images = serializers.ListField(
        child=serializers.ImageField(), write_only=True, required=False
    )

    class Meta:
        model = Part
        fields = [
            "title", "category", "make", "vehicle_model", "year_from", "year_to", "engine",
            "part_number", "condition", "position", "description", "price", "stock", "store",
            "address", "status", "uploaded_images",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            # Solo puedes usar TUS tiendas y TUS direcciones (o las del dueño si eres admin editando)
            owner = self.instance.seller if isinstance(self.instance, Part) else request.user
            self.fields["store"].queryset = Store.objects.filter(owner=owner, is_active=True)
            self.fields["address"].queryset = Address.objects.filter(user=owner)

    def validate_title(self, value):
        value = value.strip()
        if len(value) < 5:
            raise serializers.ValidationError("Escribe un título un poco más descriptivo.")
        return value

    def validate_uploaded_images(self, images):
        max_mb = settings.YP["MAX_IMAGE_MB"]
        for img in images:
            if img.size > max_mb * 1024 * 1024:
                raise serializers.ValidationError(f"Cada foto debe pesar máximo {max_mb} MB.")
        return images

    def validate(self, attrs):
        get = lambda f: attrs.get(f, getattr(self.instance, f, None))  # noqa: E731
        year_from, year_to = get("year_from"), get("year_to")
        max_year = timezone.now().year + 1
        for field, year in (("year_from", year_from), ("year_to", year_to)):
            if year and not (1950 <= year <= max_year):
                raise serializers.ValidationError({field: f"El año debe estar entre 1950 y {max_year}."})
        if year_from and year_to and year_from > year_to:
            raise serializers.ValidationError({"year_to": "El año final no puede ser menor al inicial."})

        images = attrs.get("uploaded_images", [])
        existing = self.instance.images.count() if self.instance else 0
        max_images = settings.YP["MAX_IMAGES_PER_PART"]
        if existing + len(images) > max_images:
            raise serializers.ValidationError({"uploaded_images": f"Máximo {max_images} fotos por pieza."})

        # Si eligió tienda y no dirección, se usa la dirección de la tienda
        store = attrs.get("store")
        if not get("address") and store and store.address_id:
            attrs["address"] = store.address
        if not attrs.get("address", getattr(self.instance, "address", None)):
            raise serializers.ValidationError({"address": "Indica dónde se encuentra la pieza."})
        return attrs

    def _save_images(self, part, images):
        start = part.images.count()
        for i, img in enumerate(images):
            PartImage.objects.create(part=part, image=optimize_image(img), order=start + i)

    def create(self, validated_data):
        images = validated_data.pop("uploaded_images", [])
        part = Part.objects.create(seller=self.context["request"].user, **validated_data)
        self._save_images(part, images)
        return part

    def update(self, instance, validated_data):
        images = validated_data.pop("uploaded_images", [])
        instance = super().update(instance, validated_data)
        self._save_images(instance, images)
        return instance
