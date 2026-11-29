from urllib.parse import quote

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import Address
from apps.accounts.serializers import PublicAddressSerializer, PublicUserSerializer
from apps.catalog.models import Make
from apps.catalog.serializers import MakeSerializer
from apps.common.utils import map_point, optimize_image, whatsapp_number
from apps.stores.models import Store
from apps.stores.serializers import StoreMiniSerializer

from .models import Vehicle, VehicleImage, VehicleListing


def _validate_year(year):
    max_year = timezone.now().year + 1
    if not (1950 <= year <= max_year):
        raise serializers.ValidationError(f"El año debe estar entre 1950 y {max_year}.")
    return year


class VehicleSerializer(serializers.ModelSerializer):
    """Auto del garage (privado)."""

    make = serializers.PrimaryKeyRelatedField(queryset=Make.objects.all())
    make_detail = MakeSerializer(source="make", read_only=True)
    label = serializers.SerializerMethodField()
    search_params = serializers.SerializerMethodField()

    class Meta:
        model = Vehicle
        fields = [
            "id", "make", "make_detail", "model", "year", "version", "engine", "color", "nickname", "vin",
            "photo", "is_primary", "label", "search_params", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def get_label(self, obj):
        return obj.nickname or f"{obj.make.name} {obj.model} {obj.year}"

    def get_search_params(self, obj):
        """Filtros del catálogo para buscar piezas de este auto."""
        return {"make": obj.make.slug, "model": obj.model, "year": obj.year}

    def validate_year(self, value):
        return _validate_year(value)

    def validate_vin(self, value):
        return value.strip().upper()

    def validate_photo(self, value):
        return optimize_image(value, max_side=1200) if value else value

    def validate(self, attrs):
        request = self.context["request"]
        if self.instance is None and request.user.vehicles.count() >= 10:
            raise serializers.ValidationError("Puedes tener máximo 10 autos en tu garage.")
        return attrs


class VehicleImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = VehicleImage
        fields = ["id", "image", "order"]


class VehicleListingListSerializer(serializers.ModelSerializer):
    title = serializers.CharField(read_only=True)
    make = serializers.CharField(source="make.name", read_only=True)
    condition_label = serializers.CharField(source="get_condition_display", read_only=True)
    transmission_label = serializers.CharField(source="get_transmission_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    main_image = serializers.SerializerMethodField()
    store = StoreMiniSerializer(read_only=True)
    seller_username = serializers.CharField(source="seller.username", read_only=True)
    map_point = serializers.SerializerMethodField()

    class Meta:
        model = VehicleListing
        fields = [
            "id", "title", "make", "model", "year", "version", "mileage_km", "transmission", "transmission_label",
            "condition", "condition_label", "price", "negotiable", "location_state", "location_city", "main_image",
            "store", "seller_username", "status", "status_label", "views_count", "map_point", "created_at",
        ]

    def get_main_image(self, obj):
        images = list(obj.images.all())
        if not images:
            return None
        request = self.context.get("request")
        url = images[0].image.url
        return request.build_absolute_uri(url) if request and url.startswith("/") else url

    def get_map_point(self, obj):
        exact = bool(obj.store and obj.store.address_id and obj.store.address_id == obj.address_id)
        return map_point(obj.address, exact=exact)


class VehicleListingDetailSerializer(VehicleListingListSerializer):
    make = MakeSerializer(read_only=True)
    images = VehicleImageSerializer(many=True, read_only=True)
    seller = PublicUserSerializer(read_only=True)
    location = PublicAddressSerializer(source="address", read_only=True)
    fuel_label = serializers.CharField(source="get_fuel_display", read_only=True)
    body_type_label = serializers.CharField(source="get_body_type_display", read_only=True)
    documents_label = serializers.CharField(source="get_documents_display", read_only=True)
    whatsapp_link = serializers.SerializerMethodField()
    phone = serializers.SerializerMethodField()
    is_owner = serializers.SerializerMethodField()
    address_id = serializers.IntegerField(read_only=True)
    store_id = serializers.IntegerField(read_only=True)

    class Meta(VehicleListingListSerializer.Meta):
        fields = VehicleListingListSerializer.Meta.fields + [
            "images", "seller", "location", "fuel", "fuel_label", "body_type", "body_type_label", "color",
            "documents", "documents_label", "description", "whatsapp_link", "phone", "is_owner", "address_id", "store_id",
        ]

    def get_whatsapp_link(self, obj):
        number = whatsapp_number((obj.store.whatsapp if obj.store else "") or obj.seller.whatsapp)
        if not number:
            return None
        text = f"Hola, vi tu {obj.title} en YonkeParts ({settings.FRONTEND_URL}/autos/{obj.id}). ¿Sigue disponible?"
        return f"https://wa.me/{number}?text={quote(text)}"

    def get_phone(self, obj):
        return (obj.store.phone if obj.store else "") or ""

    def get_is_owner(self, obj):
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and obj.seller_id == request.user.id)


class VehicleListingWriteSerializer(serializers.ModelSerializer):
    make = serializers.PrimaryKeyRelatedField(queryset=Make.objects.all())
    store = serializers.PrimaryKeyRelatedField(queryset=Store.objects.none(), required=False, allow_null=True)
    address = serializers.PrimaryKeyRelatedField(queryset=Address.objects.none(), required=False, allow_null=True)
    uploaded_images = serializers.ListField(child=serializers.ImageField(), write_only=True, required=False)

    class Meta:
        model = VehicleListing
        fields = [
            "make", "model", "year", "version", "mileage_km", "transmission", "fuel", "body_type", "color",
            "condition", "documents", "price", "negotiable", "description", "store", "address", "status",
            "uploaded_images",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            owner = self.instance.seller if isinstance(self.instance, VehicleListing) else request.user
            self.fields["store"].queryset = Store.objects.filter(owner=owner, is_active=True)
            self.fields["address"].queryset = Address.objects.filter(user=owner)

    def validate_year(self, value):
        return _validate_year(value)

    def validate_uploaded_images(self, images):
        max_mb = settings.YP["MAX_IMAGE_MB"]
        for img in images:
            if img.size > max_mb * 1024 * 1024:
                raise serializers.ValidationError(f"Cada foto debe pesar máximo {max_mb} MB.")
        return images

    def validate_status(self, value):
        """Un auto pausado por moderación solo lo puede reactivar un moderador."""
        request = self.context.get("request")
        if (
            self.instance is not None and self.instance.moderation_paused and value == "activa"
            and not (request and request.user.is_moderator_role)
        ):
            raise serializers.ValidationError("Este anuncio lo pausó moderación por un reporte. Escríbenos a soporte para revisarlo.")
        return value

    def validate(self, attrs):
        from apps.billing.services import get_plan

        request = self.context["request"]
        get = lambda f: attrs.get(f, getattr(self.instance, f, None))  # noqa: E731
        # Sin documentos para circular solo se permite anunciar como desarme
        if get("documents") == VehicleListing.Documents.PARTS_ONLY and get("condition") != VehicleListing.Condition.PARTS:
            raise serializers.ValidationError(
                {"documents": "Un auto sin documentos para circular solo se puede anunciar «Para piezas / desarme»."}
            )
        existing = self.instance.images.count() if self.instance else 0
        if existing + len(attrs.get("uploaded_images", [])) > 12:
            raise serializers.ValidationError({"uploaded_images": "Máximo 12 fotos por auto."})
        if self.instance is None and not request.user.is_admin_role:
            plan = get_plan(request.user)
            active = request.user.vehicle_listings.filter(status=VehicleListing.Status.ACTIVE).count()
            if active >= plan.max_vehicle_listings:
                raise serializers.ValidationError(
                    f"Tu plan {plan.name} permite {plan.max_vehicle_listings} auto(s) anunciado(s) a la vez. Mejora tu plan para anunciar más."
                )
        store = attrs.get("store")
        if not get("address") and store and store.address_id:
            attrs["address"] = store.address
        if not attrs.get("address", getattr(self.instance, "address", None)):
            raise serializers.ValidationError({"address": "Indica dónde se puede ver el auto."})
        return attrs

    def _save_images(self, listing, images):
        start = listing.images.count()
        for i, img in enumerate(images):
            VehicleImage.objects.create(listing=listing, image=optimize_image(img), order=start + i)

    def create(self, validated_data):
        images = validated_data.pop("uploaded_images", [])
        listing = VehicleListing.objects.create(seller=self.context["request"].user, **validated_data)
        self._save_images(listing, images)
        return listing

    def update(self, instance, validated_data):
        images = validated_data.pop("uploaded_images", [])
        instance = super().update(instance, validated_data)
        self._save_images(instance, images)
        return instance
