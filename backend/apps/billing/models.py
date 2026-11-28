"""
Monetización de YonkeParts (modelo freemium para vendedores):

1. Comisión por venta: un % de cada pedido pagado. Baja en planes de pago.
2. Planes mensuales para vendedores (Gratis / Pro / Yonke): más piezas, más tiendas,
   menor comisión, destacados incluidos e insignia.
3. Destacados (boost): la pieza sale primero en búsquedas y en el home por N días.
   Se pagan por separado o se usan los créditos mensuales del plan.
"""
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.common.models import TimeStampedModel


class Plan(models.Model):
    code = models.SlugField("código", max_length=20, unique=True)
    name = models.CharField("nombre", max_length=40)
    tagline = models.CharField("descripción corta", max_length=120, blank=True)
    price_monthly = models.DecimalField("precio mensual (MXN)", max_digits=8, decimal_places=2, default=0)
    commission_percent = models.DecimalField("comisión por venta %", max_digits=5, decimal_places=2)
    max_active_parts = models.PositiveIntegerField("piezas activas máx.", null=True, blank=True, help_text="Vacío = ilimitadas")
    max_stores = models.PositiveSmallIntegerField("tiendas máx.", default=1)
    monthly_boosts = models.PositiveSmallIntegerField("destacados incluidos al mes", default=0)
    max_vehicle_listings = models.PositiveSmallIntegerField("autos anunciados a la vez", default=1)
    max_staff = models.PositiveSmallIntegerField("personas en el equipo", default=1)
    can_bulk_import = models.BooleanField("carga masiva desde Excel o CSV", default=False)
    has_badge = models.BooleanField("insignia en perfil", default=False)
    has_stats = models.BooleanField("estadísticas de ventas", default=False)
    is_active = models.BooleanField(default=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "plan"
        verbose_name_plural = "planes"
        ordering = ["order"]

    def __str__(self):
        return self.name

    @property
    def is_free(self):
        return self.price_monthly == 0


class Subscription(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "activa", "Activa"
        CANCELLED = "cancelada", "Cancelada (vigente hasta fin de periodo)"
        EXPIRED = "vencida", "Vencida"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="subscription")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    current_period_start = models.DateTimeField(default=timezone.now)
    current_period_end = models.DateTimeField()

    class Meta:
        verbose_name = "suscripción"
        verbose_name_plural = "suscripciones"

    def __str__(self):
        return f"{self.user} · {self.plan}"

    @property
    def is_current(self):
        return self.status != self.Status.EXPIRED and self.current_period_end > timezone.now()


class Boost(models.Model):
    """Pieza destacada por un periodo."""

    class Source(models.TextChoices):
        PLAN = "plan", "Incluido en el plan"
        PAID = "pagado", "Pagado"
        ADMIN = "admin", "Cortesía del admin"

    part = models.ForeignKey("catalog.Part", on_delete=models.CASCADE, related_name="boosts")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="boosts")
    source = models.CharField(max_length=10, choices=Source.choices)
    starts_at = models.DateTimeField(default=timezone.now)
    ends_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "destacado"
        verbose_name_plural = "destacados"
        ordering = ["-created_at"]

    @classmethod
    def active(cls):
        now = timezone.now()
        return cls.objects.filter(starts_at__lte=now, ends_at__gt=now)

    @staticmethod
    def default_end():
        return timezone.now() + timedelta(days=settings.YP["BOOST_DAYS"])


class Charge(models.Model):
    """Registro de ingresos de la plataforma que no son comisión (planes y destacados)."""

    class Kind(models.TextChoices):
        SUBSCRIPTION = "suscripcion", "Suscripción"
        BOOST = "destacado", "Destacado"
        AD = "anuncio", "Publicidad"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="charges")
    kind = models.CharField(max_length=15, choices=Kind.choices)
    description = models.CharField(max_length=150)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    provider_reference = models.CharField(max_length=100, blank=True)
    card_last4 = models.CharField(max_length=4, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "cobro"
        verbose_name_plural = "cobros"
        ordering = ["-created_at"]


class FiscalProfile(TimeStampedModel):
    """Datos fiscales del vendedor para facturar sus pagos a YonkeParts (CFDI 4.0)."""

    class Regime(models.TextChoices):
        # Regímenes más comunes entre yonkes, refaccionarias y talleres (catálogo c_RegimenFiscal del SAT)
        GENERAL_PM = "601", "601 · General de Ley Personas Morales"
        PM_NO_LUCRO = "603", "603 · Personas Morales con Fines no Lucrativos"
        SUELDOS = "605", "605 · Sueldos y Salarios"
        ARRENDAMIENTO = "606", "606 · Arrendamiento"
        SIN_OBLIGACIONES = "616", "616 · Sin obligaciones fiscales"
        ACTIVIDAD_EMPRESARIAL = "612", "612 · Personas Físicas con Actividades Empresariales y Profesionales"
        PLATAFORMAS = "625", "625 · Actividades Empresariales con ingresos a través de Plataformas Tecnológicas"
        RESICO = "626", "626 · Régimen Simplificado de Confianza (RESICO)"

    class Use(models.TextChoices):
        GASTOS = "G03", "G03 · Gastos en general"
        SIN_EFECTOS = "S01", "S01 · Sin efectos fiscales"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="fiscal_profile")
    rfc = models.CharField("RFC", max_length=13)
    legal_name = models.CharField("razón social (como en la Constancia de Situación Fiscal)", max_length=254)
    tax_regime = models.CharField("régimen fiscal", max_length=3, choices=Regime.choices)
    zip_code = models.CharField("código postal fiscal", max_length=5)
    cfdi_use = models.CharField("uso del CFDI", max_length=3, choices=Use.choices, default=Use.GASTOS)
    email = models.EmailField("correo para recibir facturas", blank=True)
    auto_invoice = models.BooleanField("facturar automáticamente cada pago", default=True)

    class Meta:
        verbose_name = "datos fiscales"
        verbose_name_plural = "datos fiscales"

    def __str__(self):
        return f"{self.rfc} · {self.legal_name}"


class Invoice(TimeStampedModel):
    """Factura (CFDI) de un cargo de YonkeParts: plan, destacado o publicidad."""

    class Status(models.TextChoices):
        ISSUED = "emitida", "Emitida"
        ERROR = "error", "Con error"
        CANCELLED = "cancelada", "Cancelada"

    charge = models.OneToOneField(Charge, on_delete=models.CASCADE, related_name="invoice")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="invoices")
    status = models.CharField(max_length=10, choices=Status.choices)
    provider = models.CharField(max_length=20)
    provider_id = models.CharField(max_length=100, blank=True)
    uuid = models.CharField("folio fiscal (UUID)", max_length=40, blank=True)
    rfc = models.CharField(max_length=13, blank=True)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    error = models.CharField(max_length=500, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "factura"
        verbose_name_plural = "facturas"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.uuid or self.status} · {self.charge}"
