"""Serializadores del catálogo de autopartes."""
from django.conf import settings
from urllib.parse import quote

from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import Address
from apps.accounts.serializers import PublicAddressSerializer, PublicUserSerializer
from apps.common.utils import map_point, optimize_image, whatsapp_number
from apps.stores.models import Store
from apps.stores.serializers import StoreMiniSerializer, rating_summary

from .models import Bundle, BundleItem, Category, Make, Part, PartImage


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
    map_point = serializers.SerializerMethodField()
    is_boosted = serializers.SerializerMethodField()
    seller_badge = serializers.SerializerMethodField()
    online_payment = serializers.BooleanField(read_only=True)

    class Meta:
        model = Part
        fields = [
            "id", "title", "price", "final_price", "offer", "condition", "condition_label",
            "status", "status_label", "category", "make", "vehicle_model", "year_from", "year_to",
            "location_state", "location_city", "main_image", "store", "seller_username", "moderation_paused",
            "seller_verified", "seller_badge", "rating_avg", "rating_count", "stock", "views_count",
            "map_point", "is_boosted", "online_payment", "availability_asked_at", "auto_paused", "created_at",
        ]

    def get_map_point(self, obj):
        # Pieza de tienda: ubicación exacta de la tienda. Particular: aproximada (~1 km).
        if obj.store and obj.store.address_id and obj.address_id == obj.store.address_id:
            return map_point(obj.address, exact=True)
        return map_point(obj.address, exact=False)

    def get_is_boosted(self, obj):
        return bool(getattr(obj, "is_boosted", False))

    def get_seller_badge(self, obj):
        return getattr(obj, "seller_badge", None)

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
    whatsapp_link = serializers.SerializerMethodField()
    is_favorite_store = serializers.SerializerMethodField()
    is_favorite_seller = serializers.SerializerMethodField()
    fits_my_vehicles = serializers.SerializerMethodField()
    contact_phone = serializers.SerializerMethodField()
    directions_url = serializers.SerializerMethodField()
    bundles = serializers.SerializerMethodField()

    def get_bundles(self, obj):
        """Paquetes activos que incluyen esta pieza."""
        return [
            {"id": b.id, "title": b.title, "price": str(b.price)}
            for b in Bundle.objects.filter(items__part=obj, status=Bundle.Status.ACTIVE).distinct()[:5]
            if b.available_quantity
        ]

    def get_contact_phone(self, obj):
        """Teléfono para el botón Llamar: el de la tienda o el del vendedor."""
        return (obj.store.phone if obj.store else "") or obj.seller.phone or obj.seller.whatsapp or None

    def get_directions_url(self, obj):
        # Solo para piezas de tienda (ubicación exacta y pública); el particular comparte su ubicación por mensaje
        if obj.store and obj.store.address_id and obj.address_id == obj.store.address_id and obj.address.latitude:
            return f"https://www.google.com/maps/dir/?api=1&destination={obj.address.latitude},{obj.address.longitude}"
        return None

    def get_fits_my_vehicles(self, obj):
        """Autos del garage del usuario con los que la pieza parece compatible."""
        user = self._user()
        if not user:
            return None
        vehicles = list(user.vehicles.select_related("make"))
        if not vehicles:
            return None
        return [
            {"id": v.id, "label": v.nickname or f"{v.make.name} {v.model} {v.year}"} for v in vehicles if v.fits(obj)
        ]

    class Meta(PartListSerializer.Meta):
        fields = PartListSerializer.Meta.fields + [
            "description", "engine", "part_number", "position", "position_label", "images",
            "seller", "seller_rating", "location", "is_owner", "address_id", "store_id",
            "whatsapp_link", "is_favorite_store", "is_favorite_seller", "fits_my_vehicles", "contact_phone",
            "directions_url", "accepts_online_payment", "bundles", "updated_at",
        ]

    def get_seller_rating(self, obj):
        from apps.reviews.models import Review

        return rating_summary(Review.objects.filter(part__seller=obj.seller, is_visible=True))

    def get_whatsapp_link(self, obj):
        """Enlace a WhatsApp con mensaje prellenado sobre la pieza."""
        number = whatsapp_number((obj.store.whatsapp if obj.store else "") or obj.seller.whatsapp)
        if not number:
            return None
        from django.conf import settings

        text = f"Hola, vi tu pieza «{obj.title}» en YonkeParts ({settings.FRONTEND_URL}/partes/{obj.id}). ¿Sigue disponible?"
        return f"https://wa.me/{number}?text={quote(text)}"

    def _user(self):
        request = self.context.get("request")
        return request.user if request and request.user.is_authenticated else None

    def get_is_favorite_store(self, obj):
        user = self._user()
        return bool(user and obj.store and obj.store.favorited_by.filter(user=user).exists())

    def get_is_favorite_seller(self, obj):
        user = self._user()
        return bool(user and obj.seller.favorited_by.filter(user=user).exists())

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
            "address", "status", "uploaded_images", "accepts_online_payment",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            from django.db.models import Q

            from apps.team.services import stores_with_perm

            # Tiendas: las tuyas o donde eres empleado con permiso de piezas. Direcciones: las del vendedor.
            owner = self.instance.seller if isinstance(self.instance, Part) else request.user
            self.fields["store"].queryset = Store.objects.filter(
                Q(owner=owner) | Q(id__in=stores_with_perm(request.user, "can_manage_parts")), is_active=True
            )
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

    def validate_status(self, value):
        """Una pieza pausada por moderación solo la puede reactivar un moderador."""
        request = self.context.get("request")
        if (
            self.instance is not None and self.instance.moderation_paused and value == Part.Status.ACTIVE
            and not (request and request.user.is_moderator_role)
        ):
            raise serializers.ValidationError("Esta pieza la pausó moderación por un reporte. Escríbenos a soporte para revisarla.")
        return value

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

        # Límite de piezas activas según el plan del vendedor
        becomes_active = attrs.get("status", Part.Status.ACTIVE if self.instance is None else self.instance.status) == Part.Status.ACTIVE
        was_active = self.instance is not None and self.instance.status == Part.Status.ACTIVE
        if becomes_active and not was_active:
            from .views import active_limit_error

            store = attrs.get("store")
            owner = self.instance.seller if self.instance else (store.owner if store else self.context["request"].user)
            limit_error = active_limit_error(owner)
            if limit_error:
                raise serializers.ValidationError({"status": limit_error})

        # Empleado publicando para la tienda de otro: la pieza es del dueño y se ubica en la tienda
        store = attrs.get("store")
        request = self.context["request"]
        if store and store.owner_id != request.user.id and self.instance is None:
            if not store.address_id:
                raise serializers.ValidationError({"store": "La tienda no tiene dirección registrada. Pídele al dueño que la agregue."})
            attrs["address"] = store.address
        # Si eligió tienda y no dirección, se usa la dirección de la tienda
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
        user = self.context["request"].user
        store = validated_data.get("store")
        seller = store.owner if store and store.owner_id != user.id else user
        part = Part.objects.create(seller=seller, created_by=user if seller != user else None, **validated_data)
        self._save_images(part, images)
        return part

    def update(self, instance, validated_data):
        images = validated_data.pop("uploaded_images", [])
        instance = super().update(instance, validated_data)
        self._save_images(instance, images)
        return instance


# ---------------------------------------------------------------------------
# Paquetes
# ---------------------------------------------------------------------------
def _image_url(context, image):
    if not image:
        return None
    request = context.get("request")
    url = image.image.url
    return request.build_absolute_uri(url) if request and url.startswith("/") else url


class BundleItemSerializer(serializers.ModelSerializer):
    title = serializers.CharField(source="part.title", read_only=True)
    price = serializers.DecimalField(source="part.final_price", max_digits=10, decimal_places=2, read_only=True)
    stock = serializers.IntegerField(source="part.stock", read_only=True)
    image = serializers.SerializerMethodField()
    fitment = serializers.SerializerMethodField()

    class Meta:
        model = BundleItem
        fields = ["part", "quantity", "title", "price", "stock", "image", "fitment"]

    def get_image(self, obj):
        return _image_url(self.context, obj.part.main_image)

    def get_fitment(self, obj):
        p = obj.part
        bits = [p.make.name if p.make else "", p.vehicle_model]
        years = f"{p.year_from}–{p.year_to}" if p.year_from and p.year_to else str(p.year_from or p.year_to or "")
        return " ".join(b for b in bits + [years] if b) or "Universal"


class BundleSerializer(serializers.ModelSerializer):
    """Lectura: tarjeta y detalle de paquete."""

    items = BundleItemSerializer(many=True, read_only=True)
    store = StoreMiniSerializer(read_only=True)
    seller_username = serializers.CharField(source="seller.username", read_only=True)
    available_quantity = serializers.IntegerField(read_only=True)
    regular_price = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    savings = serializers.SerializerMethodField()
    online_payment = serializers.BooleanField(read_only=True)
    main_image = serializers.SerializerMethodField()
    whatsapp_link = serializers.SerializerMethodField()
    contact_phone = serializers.SerializerMethodField()
    location_city = serializers.SerializerMethodField()
    is_owner = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Bundle
        fields = [
            "id", "title", "description", "price", "regular_price", "savings", "status", "status_label",
            "available_quantity", "online_payment", "accepts_online_payment", "items", "store", "seller_username",
            "main_image", "whatsapp_link", "contact_phone", "location_city", "is_owner", "created_at",
        ]

    def get_savings(self, obj):
        diff = obj.regular_price - obj.price
        return str(diff) if diff > 0 else "0"

    def get_main_image(self, obj):
        return _image_url(self.context, obj.main_image)

    def get_whatsapp_link(self, obj):
        number = whatsapp_number((obj.store.whatsapp if obj.store else "") or obj.seller.whatsapp)
        if not number:
            return None
        text = f"Hola, me interesa tu paquete «{obj.title}» en YonkeParts ({settings.FRONTEND_URL}/paquetes/{obj.id}). ¿Sigue disponible?"
        return f"https://wa.me/{number}?text={quote(text)}"

    def get_contact_phone(self, obj):
        return (obj.store.phone if obj.store else "") or obj.seller.phone or obj.seller.whatsapp or None

    def get_location_city(self, obj):
        lines = obj.lines()
        address = lines[0].part.address if lines else None
        return address.city if address else None

    def get_is_owner(self, obj):
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and obj.seller_id == request.user.id)


class BundleWriteSerializer(serializers.ModelSerializer):
    """Alta/edición: items = [{"part": id, "quantity": n}, ...] (mínimo 2 piezas del mismo vendedor y tienda)."""

    items = serializers.ListField(child=serializers.DictField(), write_only=True)
    store = serializers.PrimaryKeyRelatedField(queryset=Store.objects.all(), required=False, allow_null=True)

    class Meta:
        model = Bundle
        fields = ["title", "description", "price", "status", "store", "accepts_online_payment", "items"]

    def validate_items(self, items):
        clean = {}
        for raw in items:
            try:
                part_id, qty = int(raw.get("part")), int(raw.get("quantity", 1))
            except (TypeError, ValueError):
                raise serializers.ValidationError("Cada pieza necesita su id y cantidad.") from None
            if qty < 1:
                raise serializers.ValidationError("La cantidad mínima por pieza es 1.")
            clean[part_id] = clean.get(part_id, 0) + qty
        if len(clean) < 2:
            raise serializers.ValidationError("Un paquete necesita al menos 2 piezas distintas.")
        return clean

    def validate(self, attrs):
        from apps.team.services import store_perm

        request = self.context["request"]
        items = attrs.get("items")
        store = attrs.get("store", getattr(self.instance, "store", None))
        if store and not store_perm(request.user, store, "can_manage_parts"):
            raise serializers.ValidationError({"store": "No puedes crear paquetes en esta tienda."})
        seller = store.owner if store else (self.instance.seller if self.instance else request.user)
        if items is not None:
            parts = {p.id: p for p in Part.objects.filter(id__in=list(items))}
            if len(parts) != len(items):
                raise serializers.ValidationError({"items": "Alguna pieza ya no existe."})
            for part in parts.values():
                if part.seller_id != seller.id or part.store_id != (store.id if store else None):
                    raise serializers.ValidationError(
                        {"items": f"«{part.title}» no es de {'la tienda ' + store.name if store else 'tus piezas a tu nombre'}. "
                                  "Todas las piezas del paquete deben ser del mismo lugar."}
                    )
            attrs["_parts"] = parts
        attrs["_seller"] = seller
        return attrs

    def _save_items(self, bundle, items):
        bundle.items.all().delete()
        BundleItem.objects.bulk_create([BundleItem(bundle=bundle, part_id=pid, quantity=qty) for pid, qty in items.items()])

    def create(self, validated_data):
        items = validated_data.pop("items")
        validated_data.pop("_parts", None)
        seller = validated_data.pop("_seller")
        user = self.context["request"].user
        bundle = Bundle.objects.create(seller=seller, created_by=user if user != seller else None, **validated_data)
        self._save_items(bundle, items)
        return bundle

    def update(self, instance, validated_data):
        items = validated_data.pop("items", None)
        validated_data.pop("_parts", None)
        validated_data.pop("_seller", None)
        instance = super().update(instance, validated_data)
        if items is not None:
            self._save_items(instance, items)
        return instance
