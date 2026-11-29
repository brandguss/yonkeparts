"""
Mi garage (los autos del usuario, para buscar piezas compatibles) y
clasificados de autos (publicidad: la compraventa la formalizan las partes fuera de la plataforma).
"""
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q

from apps.common.models import TimeStampedModel


class Vehicle(TimeStampedModel):
    """Auto en el garage del usuario."""

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="vehicles")
    make = models.ForeignKey("catalog.Make", on_delete=models.PROTECT, related_name="garage_vehicles", verbose_name="marca")
    model = models.CharField("modelo", max_length=60)
    year = models.PositiveSmallIntegerField("año")
    version = models.CharField("versión", max_length=60, blank=True, help_text="Ej. GLS, Sport, Custom")
    engine = models.CharField("motor", max_length=40, blank=True)
    color = models.CharField(max_length=30, blank=True)
    nickname = models.CharField("apodo", max_length=40, blank=True, help_text="Ej. «El Tsurito»")
    # NIV/VIN opcional y privado: nunca se muestra públicamente
    vin = models.CharField(
        "NIV (VIN)", max_length=17, blank=True,
        validators=[RegexValidator(r"^[A-HJ-NPR-Z0-9]{17}$", "El NIV tiene 17 caracteres (sin I, O ni Q).")],
    )
    photo = models.ImageField(upload_to="garage/%Y/%m/", blank=True, null=True)
    is_primary = models.BooleanField("auto principal", default=False)

    class Meta:
        verbose_name = "vehículo del garage"
        verbose_name_plural = "garage"
        ordering = ["-is_primary", "-created_at"]

    def __str__(self):
        return f"{self.make} {self.model} {self.year}"

    def save(self, *args, **kwargs):
        if not self.pk and not Vehicle.objects.filter(owner=self.owner).exists():
            self.is_primary = True  # El primer auto es el principal
        super().save(*args, **kwargs)
        if self.is_primary:
            Vehicle.objects.filter(owner=self.owner).exclude(pk=self.pk).update(is_primary=False)

    def fits(self, part):
        """¿La pieza es compatible con este auto? (por marca, modelo y rango de años)."""
        if part.make_id and part.make_id != self.make_id:
            return False
        if part.vehicle_model:
            a, b = part.vehicle_model.lower(), self.model.lower()
            if a not in b and b not in a:
                return False
        if part.year_from and self.year < part.year_from:
            return False
        if part.year_to and self.year > part.year_to:
            return False
        return bool(part.make_id or part.vehicle_model or part.year_from or part.year_to)


class VehicleListingQuerySet(models.QuerySet):
    def public(self):
        return self.filter(
            Q(store__isnull=True) | Q(store__is_active=True), status=VehicleListing.Status.ACTIVE, seller__is_active=True
        )


class VehicleListing(TimeStampedModel):
    """Anuncio clasificado de un auto completo."""

    class Condition(models.TextChoices):
        RUNNING = "funcional", "Funcional (para circular)"
        PARTS = "para_piezas", "Para piezas / desarme"
        DAMAGED = "siniestrado", "Siniestrado o no arranca"

    class Documents(models.TextChoices):
        ORIGINAL = "factura_original", "Factura original"
        REINVOICED = "refacturado", "Refacturado"
        IMPORTED = "importado_regularizado", "Importado y regularizado"
        PARTS_ONLY = "solo_desarme", "Sin documentos para circular (solo desarme)"

    class Transmission(models.TextChoices):
        MANUAL = "manual", "Manual"
        AUTOMATIC = "automatica", "Automática"

    class Fuel(models.TextChoices):
        GAS = "gasolina", "Gasolina"
        DIESEL = "diesel", "Diésel"
        HYBRID = "hibrido", "Híbrido"
        ELECTRIC = "electrico", "Eléctrico"
        LPG = "gas", "Gas LP"

    class Body(models.TextChoices):
        SEDAN = "sedan", "Sedán"
        HATCH = "hatchback", "Hatchback"
        SUV = "suv", "SUV"
        PICKUP = "pickup", "Pickup"
        VAN = "van", "Van / Minivan"
        COUPE = "coupe", "Coupé"
        OTHER = "otro", "Otro"

    class Status(models.TextChoices):
        ACTIVE = "activa", "Activo"
        PAUSED = "pausada", "Pausado"
        SOLD = "vendida", "Vendido"

    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="vehicle_listings")
    store = models.ForeignKey("stores.Store", on_delete=models.SET_NULL, null=True, blank=True, related_name="vehicle_listings")
    make = models.ForeignKey("catalog.Make", on_delete=models.PROTECT, related_name="vehicle_listings", verbose_name="marca")
    model = models.CharField("modelo", max_length=60)
    year = models.PositiveSmallIntegerField("año")
    version = models.CharField("versión", max_length=60, blank=True)
    mileage_km = models.PositiveIntegerField("kilometraje", null=True, blank=True)
    transmission = models.CharField(max_length=12, choices=Transmission.choices, default=Transmission.MANUAL)
    fuel = models.CharField("combustible", max_length=12, choices=Fuel.choices, default=Fuel.GAS)
    body_type = models.CharField("carrocería", max_length=12, choices=Body.choices, default=Body.SEDAN)
    color = models.CharField(max_length=30, blank=True)
    condition = models.CharField("condición", max_length=12, choices=Condition.choices, default=Condition.RUNNING)
    documents = models.CharField("documentación", max_length=25, choices=Documents.choices, default=Documents.ORIGINAL)
    price = models.DecimalField("precio", max_digits=11, decimal_places=2, validators=[MinValueValidator(Decimal("1000"))])
    negotiable = models.BooleanField("precio negociable", default=False)
    description = models.TextField("descripción", blank=True)
    address = models.ForeignKey("accounts.Address", on_delete=models.SET_NULL, null=True, blank=True, related_name="vehicle_listings")
    location_state = models.CharField(max_length=40, blank=True, db_index=True)
    location_city = models.CharField(max_length=80, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    # Pausado por un moderador (reporte): el vendedor no puede reactivarlo
    moderation_paused = models.BooleanField("pausado por moderación", default=False)
    views_count = models.PositiveIntegerField(default=0)

    objects = VehicleListingQuerySet.as_manager()

    class Meta:
        verbose_name = "auto en venta"
        verbose_name_plural = "autos en venta"
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    @property
    def title(self):
        return f"{self.make.name} {self.model} {self.year}" + (f" {self.version}" if self.version else "")

    def save(self, *args, **kwargs):
        if self.address_id:
            self.location_state = self.address.state
            self.location_city = self.address.city
        if self.moderation_paused and self.status == self.Status.ACTIVE:
            self.status = self.Status.PAUSED  # Pausado por moderación: el vendedor no lo reactiva
        super().save(*args, **kwargs)


class VehicleImage(models.Model):
    listing = models.ForeignKey(VehicleListing, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="vehicles/%Y/%m/")
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]
