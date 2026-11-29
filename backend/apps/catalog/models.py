"""Catálogo: categorías, marcas de auto, autopartes e imágenes."""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Avg, Count, Exists, OuterRef, Prefetch, Q, Subquery
from django.utils import timezone

from apps.common.models import TimeStampedModel


class Category(models.Model):
    name = models.CharField("nombre", max_length=60, unique=True)
    slug = models.SlugField(max_length=70, unique=True)
    icon = models.CharField("ícono Font Awesome", max_length=40, default="fa-gear")
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "categoría"
        verbose_name_plural = "categorías"
        ordering = ["order", "name"]

    def __str__(self):
        return self.name


class Make(models.Model):
    """Marca del vehículo (Nissan, Chevrolet, Ford...)."""

    name = models.CharField("marca", max_length=50, unique=True)
    slug = models.SlugField(max_length=60, unique=True)

    class Meta:
        verbose_name = "marca"
        verbose_name_plural = "marcas"
        ordering = ["name"]

    def __str__(self):
        return self.name


class PartQuerySet(models.QuerySet):
    def public(self):
        """Piezas visibles al público: activas, con stock, vendedor activo y tienda activa (si tiene)."""
        return self.filter(
            Q(store__isnull=True) | Q(store__is_active=True),
            status=Part.Status.ACTIVE,
            stock__gt=0,
            seller__is_active=True,
        )

    def with_listing_data(self):
        """Precarga todo lo necesario para listar sin consultas N+1."""
        from apps.billing.models import Boost, Subscription
        from apps.marketing.models import Offer
        from apps.reviews.models import Review

        now = timezone.now()
        reviews = Review.objects.filter(part=OuterRef("pk"), is_visible=True).values("part")
        badge = Subscription.objects.filter(
            user=OuterRef("seller"), current_period_end__gt=now, plan__has_badge=True
        ).exclude(status="vencida")
        return self.select_related("category", "make", "store", "seller", "address").prefetch_related(
            Prefetch("images", queryset=PartImage.objects.order_by("order", "id")),
            Prefetch("offers", queryset=Offer.objects.active(), to_attr="active_offers_list"),
        ).annotate(
            rating_avg=Subquery(reviews.annotate(a=Avg("rating")).values("a")[:1]),
            rating_count=Subquery(reviews.annotate(c=Count("id")).values("c")[:1]),
            is_boosted=Exists(Boost.objects.filter(part=OuterRef("pk"), starts_at__lte=now, ends_at__gt=now)),
            seller_badge=Subquery(badge.values("plan__name")[:1]),
        )


class Part(TimeStampedModel):
    class Condition(models.TextChoices):
        NEW = "nuevo", "Nuevo"
        USED = "usado", "Usado"
        REBUILT = "reconstruido", "Reconstruido"

    class Status(models.TextChoices):
        ACTIVE = "activa", "Activa"
        PAUSED = "pausada", "Pausada"
        SOLD = "vendida", "Vendida"

    class Position(models.TextChoices):
        NONE = "", "No aplica"
        FRONT = "delantera", "Delantera"
        REAR = "trasera", "Trasera"
        LEFT = "izquierda", "Izquierda (piloto)"
        RIGHT = "derecha", "Derecha (copiloto)"
        FRONT_LEFT = "delantera_izquierda", "Delantera izquierda"
        FRONT_RIGHT = "delantera_derecha", "Delantera derecha"
        REAR_LEFT = "trasera_izquierda", "Trasera izquierda"
        REAR_RIGHT = "trasera_derecha", "Trasera derecha"

    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="parts", verbose_name="vendedor"
    )
    store = models.ForeignKey(
        "stores.Store",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="parts",
        verbose_name="tienda",
    )
    title = models.CharField("título", max_length=150)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="parts")
    make = models.ForeignKey(
        Make, on_delete=models.PROTECT, null=True, blank=True, related_name="parts", verbose_name="marca"
    )
    vehicle_model = models.CharField("modelo del auto", max_length=60, blank=True)
    year_from = models.PositiveSmallIntegerField("año desde", null=True, blank=True)
    year_to = models.PositiveSmallIntegerField("año hasta", null=True, blank=True)
    engine = models.CharField("motor", max_length=40, blank=True)
    part_number = models.CharField("número de parte (OEM)", max_length=60, blank=True)
    condition = models.CharField("condición", max_length=20, choices=Condition.choices, default=Condition.USED)
    position = models.CharField("posición", max_length=30, choices=Position.choices, blank=True, default="")
    description = models.TextField("descripción", blank=True)
    # Texto normalizado para la búsqueda (sin acentos, en singular y con sinónimos). Ver catalog/search.py
    search_title = models.TextField(blank=True, default="", editable=False)
    search_text = models.TextField(blank=True, default="", editable=False)
    price = models.DecimalField(
        "precio", max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("1.00"))]
    )
    stock = models.PositiveIntegerField("piezas disponibles", default=1)
    address = models.ForeignKey(
        "accounts.Address",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="parts",
        verbose_name="ubicación de la pieza",
    )
    # Copia de estado/ciudad para filtrar rápido aunque cambie la dirección
    location_state = models.CharField(max_length=40, blank=True, db_index=True)
    location_city = models.CharField(max_length=80, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    views_count = models.PositiveIntegerField(default=0)
    # Forma de pago de ESTA pieza. None = usa el ajuste de la tienda o del vendedor.
    # True = acepta Pago protegido (en línea). False = solo pago por fuera (contacto directo).
    accepts_online_payment = models.BooleanField("acepta pago en línea", null=True, blank=True)
    # Inventario al día: cuándo confirmó el vendedor que sigue disponible, cuándo se le preguntó
    # y si el sistema la pausó por falta de respuesta (se reactiva con "Sigue disponible").
    availability_confirmed_at = models.DateTimeField(null=True, blank=True)
    availability_asked_at = models.DateTimeField(null=True, blank=True)
    auto_paused = models.BooleanField(default=False)
    # Pausada por un moderador (reporte): el vendedor no puede reactivarla; solo moderación la libera
    moderation_paused = models.BooleanField("pausada por moderación", default=False)
    # Si la publicó un empleado de la tienda (el vendedor sigue siendo el dueño)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="parts_created"
    )

    objects = PartQuerySet.as_manager()

    class Meta:
        verbose_name = "autoparte"
        verbose_name_plural = "autopartes"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "-created_at"]),
            models.Index(fields=["price"]),
        ]

    def __str__(self):
        return self.title

    SEARCH_SOURCES = {"title", "description", "vehicle_model", "part_number", "make", "category"}

    def refresh_search(self):
        from .search import index_text

        make = self.make.name if self.make_id else ""
        category = self.category.name if self.category_id else ""
        self.search_title = index_text(self.title)
        self.search_text = index_text(self.title, self.vehicle_model, self.part_number, make, category, (self.description or "")[:1500])

    def save(self, *args, **kwargs):
        if self.address_id:
            self.location_state = self.address.state
            self.location_city = self.address.city
        update_fields = kwargs.get("update_fields")
        # Ningún camino (editar, «sigue disponible», deshacer venta…) reactiva una pieza pausada por moderación
        if self.moderation_paused and self.status == self.Status.ACTIVE:
            self.status = self.Status.PAUSED
        if update_fields is None or self.SEARCH_SOURCES & set(update_fields):
            self.refresh_search()
            if update_fields is not None:
                kwargs["update_fields"] = set(update_fields) | {"search_title", "search_text"}
        super().save(*args, **kwargs)

    # ----- Precio con oferta -----
    @property
    def best_offer(self):
        offers = getattr(self, "active_offers_list", None)
        if offers is None:
            offers = list(self.offers.active())
        return max(offers, key=lambda o: o.discount_percent, default=None)

    @property
    def final_price(self):
        offer = self.best_offer
        if not offer:
            return self.price
        return (self.price * (100 - offer.discount_percent) / Decimal(100)).quantize(Decimal("0.01"))

    @property
    def main_image(self):
        images = list(self.images.all())
        return images[0] if images else None

    @property
    def online_payment(self):
        """Acepta Pago protegido: el ajuste de la pieza manda; si no tiene, el de la tienda o el vendedor."""
        if not settings.YP["PROTECTED_PAYMENT_ENABLED"]:
            return False  # Interruptor general apagado: solo contacto directo
        if self.accepts_online_payment is not None:
            return self.accepts_online_payment
        return self.store.accepts_online_payment if self.store_id else self.seller.accepts_online_payment

    @property
    def is_available(self):
        store_ok = self.store is None or self.store.is_active
        return self.status == self.Status.ACTIVE and self.stock > 0 and self.seller.is_active and store_ok

    @property
    def is_purchasable(self):
        """Se puede comprar en la app: disponible y con pago protegido activado."""
        return self.is_available and self.online_payment


class PartImage(models.Model):
    part = models.ForeignKey(Part, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="parts/%Y/%m/")
    order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "imagen"
        verbose_name_plural = "imágenes"
        ordering = ["order", "id"]

    def __str__(self):
        return f"Imagen {self.pk} de {self.part_id}"


class Bundle(TimeStampedModel):
    """
    Paquete armado por el vendedor (ej. afinación: aceite + filtro + bujías) con un precio propio.
    No tiene inventario propio: está disponible mientras haya existencia de todas sus piezas
    y, al venderse, se descuenta la existencia de cada pieza.
    """

    class Status(models.TextChoices):
        ACTIVE = "activo", "Activo"
        PAUSED = "pausado", "Pausado"

    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bundles")
    store = models.ForeignKey("stores.Store", on_delete=models.SET_NULL, null=True, blank=True, related_name="bundles")
    title = models.CharField("nombre del paquete", max_length=120)
    description = models.TextField("descripción", blank=True)
    price = models.DecimalField("precio del paquete", max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("1.00"))])
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    accepts_online_payment = models.BooleanField("acepta pago en línea", null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        verbose_name = "paquete"
        verbose_name_plural = "paquetes"
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def lines(self):
        return list(self.items.select_related("part", "part__store", "part__seller"))

    @property
    def available_quantity(self):
        """Cuántos paquetes completos se pueden vender con la existencia actual."""
        lines = self.lines()
        if not lines or self.status != self.Status.ACTIVE or not self.seller.is_active:
            return 0
        if self.store_id and not self.store.is_active:
            return 0
        counts = []
        for line in lines:
            part = line.part
            if part.status not in (Part.Status.ACTIVE, Part.Status.PAUSED) or part.stock < line.quantity:
                return 0
            counts.append(part.stock // line.quantity)
        return min(counts)

    @property
    def regular_price(self):
        """Lo que costarían las piezas por separado (precio con oferta incluida)."""
        return sum((line.part.final_price * line.quantity for line in self.lines()), Decimal("0"))

    @property
    def online_payment(self):
        if not settings.YP["PROTECTED_PAYMENT_ENABLED"]:
            return False
        if self.accepts_online_payment is not None:
            return self.accepts_online_payment
        return self.store.accepts_online_payment if self.store_id else self.seller.accepts_online_payment

    @property
    def is_purchasable(self):
        return self.available_quantity > 0 and self.online_payment

    @property
    def main_image(self):
        for line in self.lines():
            image = line.part.main_image
            if image:
                return image
        return None


class BundleItem(models.Model):
    bundle = models.ForeignKey(Bundle, on_delete=models.CASCADE, related_name="items")
    part = models.ForeignKey(Part, on_delete=models.CASCADE, related_name="bundle_items")
    quantity = models.PositiveSmallIntegerField(default=1)

    class Meta:
        verbose_name = "pieza del paquete"
        verbose_name_plural = "piezas del paquete"
        constraints = [models.UniqueConstraint(fields=["bundle", "part"], name="unique_bundle_part")]
