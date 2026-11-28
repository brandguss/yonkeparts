"""
Publicidad que compran los vendedores: banner del carrusel o cuadro patrocinado en el inicio,
por semana (lunes a domingo) y por ciudad, con lugares limitados y revisión del admin.
"""
import unicodedata
from datetime import date, timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.common.models import TimeStampedModel


def city_key(state, city):
    """Clave para comparar ciudades sin acentos ni mayúsculas: 'chihuahua|ciudad juarez'."""
    def clean(text):
        text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
        return " ".join(text.lower().split())

    return f"{clean(state)}|{clean(city)}"


def monday(day=None):
    day = day or timezone.localdate()
    return day - timedelta(days=day.weekday())


class AdFormat(models.Model):
    code = models.SlugField(unique=True)
    name = models.CharField(max_length=60)
    description = models.CharField(max_length=200)
    price_week = models.DecimalField("precio por semana", max_digits=8, decimal_places=2)
    slots_per_city = models.PositiveSmallIntegerField("lugares por ciudad por semana")
    max_per_seller = models.PositiveSmallIntegerField("máximo por vendedor por semana")
    min_width = models.PositiveSmallIntegerField("ancho mínimo (px)")
    min_height = models.PositiveSmallIntegerField("alto mínimo (px)")
    is_active = models.BooleanField(default=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "formato de anuncio"
        verbose_name_plural = "formatos de anuncio"
        ordering = ["order"]

    def __str__(self):
        return f"{self.name} (${self.price_week}/semana)"


class AdCity(models.Model):
    """Ciudades donde se puede comprar publicidad. Se abren desde el admin."""

    state = models.CharField(max_length=60)
    city = models.CharField(max_length=80)
    key = models.CharField(max_length=160, unique=True, editable=False)
    is_open = models.BooleanField("abierta a la venta", default=True)

    class Meta:
        verbose_name = "ciudad para anuncios"
        verbose_name_plural = "ciudades para anuncios"
        ordering = ["state", "city"]

    def save(self, *args, **kwargs):
        self.key = city_key(self.state, self.city)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.city}, {self.state}"


class AdCampaign(TimeStampedModel):
    class Status(models.TextChoices):
        REVIEW = "en_revision", "En revisión"
        APPROVED = "aprobado", "Aprobado"
        REJECTED = "rechazado", "Rechazado (corrígelo)"
        CANCELLED = "cancelado", "Cancelado y reembolsado"
        FINISHED = "finalizado", "Finalizado"

    class Target(models.TextChoices):
        STORE = "store", "Mi tienda"
        PART = "part", "Una pieza"
        BUNDLE = "bundle", "Un paquete"

    # Estados que ocupan su lugar en el calendario (el rechazado lo conserva mientras lo corrige)
    HOLDING = [Status.REVIEW, Status.APPROVED, Status.REJECTED]

    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ad_campaigns")
    store = models.ForeignKey("stores.Store", on_delete=models.SET_NULL, null=True, blank=True, related_name="ad_campaigns")
    format = models.ForeignKey(AdFormat, on_delete=models.PROTECT, related_name="campaigns")
    city = models.ForeignKey(AdCity, on_delete=models.PROTECT, related_name="campaigns")
    title = models.CharField("título", max_length=60)
    subtitle = models.CharField("subtítulo", max_length=120, blank=True)
    cta_text = models.CharField("texto del botón", max_length=24, default="Ver más")
    image = models.ImageField(upload_to="ads/%Y/%m/")
    target_type = models.CharField(max_length=10, choices=Target.choices)
    target_id = models.PositiveIntegerField()
    link_url = models.CharField(max_length=200)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.REVIEW)
    reject_reason = models.CharField(max_length=300, blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    # Cobro
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    price_detail = models.JSONField(default=dict, blank=True)
    plan_credit_used = models.BooleanField(default=False)
    payment_reference = models.CharField(max_length=100, blank=True)
    card_last4 = models.CharField(max_length=4, blank=True)
    refunded_at = models.DateTimeField(null=True, blank=True)
    # Semanas compradas (lunes) y desempeño
    first_week = models.DateField()
    last_week = models.DateField()
    impressions = models.PositiveIntegerField(default=0)
    clicks = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "anuncio de vendedor"
        verbose_name_plural = "anuncios de vendedores"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.format.name}: {self.title} ({self.city})"

    @property
    def advertiser(self):
        return self.store.name if self.store_id else self.seller.username

    @property
    def is_running(self):
        return self.status == self.Status.APPROVED and self.slots.filter(week_start=monday()).exists()


class AdSlot(models.Model):
    """Un lugar ocupado: una semana de un formato en una ciudad."""

    campaign = models.ForeignKey(AdCampaign, on_delete=models.CASCADE, related_name="slots")
    format = models.ForeignKey(AdFormat, on_delete=models.CASCADE, related_name="+")
    city = models.ForeignKey(AdCity, on_delete=models.CASCADE, related_name="+")
    week_start = models.DateField(db_index=True)

    class Meta:
        verbose_name = "semana de anuncio"
        verbose_name_plural = "semanas de anuncio"
        ordering = ["week_start"]
        constraints = [models.UniqueConstraint(fields=["campaign", "week_start"], name="one_slot_per_week")]

    @property
    def week_end(self):
        return self.week_start + timedelta(days=6)


def week_label(start: date):
    end = start + timedelta(days=6)
    months = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
    if start.month == end.month:
        return f"{start.day}–{end.day} {months[end.month - 1]}"
    return f"{start.day} {months[start.month - 1]} – {end.day} {months[end.month - 1]}"
