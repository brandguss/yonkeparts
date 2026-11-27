"""Publicidad: banners del home (admin) y ofertas sobre piezas."""
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.common.models import TimeStampedModel


class Banner(TimeStampedModel):
    """Banner principal del home. Solo lo administra el admin."""

    title = models.CharField("título", max_length=100)
    subtitle = models.CharField("subtítulo", max_length=200, blank=True)
    image = models.ImageField(upload_to="banners/%Y/%m/", blank=True, null=True)
    cta_text = models.CharField("texto del botón", max_length=40, blank=True, default="Ver más")
    link_url = models.CharField(
        "enlace", max_length=300, blank=True, help_text="Ruta interna (/buscar?on_offer=true) o URL completa."
    )
    is_active = models.BooleanField("activo", default=True)
    order = models.PositiveSmallIntegerField("orden", default=0)
    starts_at = models.DateTimeField("inicia", null=True, blank=True)
    ends_at = models.DateTimeField("termina", null=True, blank=True)
    # Publicidad por zona: vacío = se muestra en todo el país
    advertiser = models.CharField("anunciante", max_length=120, blank=True)
    state = models.CharField("estado", max_length=60, blank=True)
    city = models.CharField("ciudad", max_length=80, blank=True)
    impressions = models.PositiveIntegerField("veces mostrado", default=0)
    clicks = models.PositiveIntegerField("clics", default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "banner"
        verbose_name_plural = "banners"
        ordering = ["order", "-created_at"]

    def __str__(self):
        return self.title

    @classmethod
    def visible(cls, state="", city=""):
        """Banners vigentes: nacionales + los de la zona del usuario (los locales primero)."""
        now = timezone.now()
        qs = cls.objects.filter(
            Q(starts_at__isnull=True) | Q(starts_at__lte=now),
            Q(ends_at__isnull=True) | Q(ends_at__gte=now),
            is_active=True,
        )
        qs = qs.filter(Q(state="") | Q(state__iexact=state or "-")).filter(Q(city="") | Q(city__iexact=city or "-"))
        from django.db.models import Case, IntegerField, Value, When

        return qs.annotate(local=Case(When(city="", then=Value(0)), default=Value(1), output_field=IntegerField())).order_by(
            "-local", "order", "-created_at"
        )


class OfferQuerySet(models.QuerySet):
    def active(self):
        now = timezone.now()
        return self.filter(
            Q(ends_at__isnull=True) | Q(ends_at__gte=now),
            is_active=True,
            starts_at__lte=now,
        )


class Offer(TimeStampedModel):
    """
    Descuento sobre una pieza. El vendedor puede crear ofertas de sus piezas;
    solo el admin puede marcarlas como destacadas (aparecen en el home).
    """

    part = models.ForeignKey("catalog.Part", on_delete=models.CASCADE, related_name="offers")
    title = models.CharField("etiqueta", max_length=60, blank=True, help_text="Ej. Buen Fin, Liquidación")
    discount_percent = models.PositiveSmallIntegerField(
        "descuento %", validators=[MinValueValidator(1), MaxValueValidator(90)]
    )
    starts_at = models.DateTimeField("inicia", default=timezone.now)
    ends_at = models.DateTimeField("termina", null=True, blank=True)
    is_active = models.BooleanField("activa", default=True)
    is_featured = models.BooleanField("destacada en home", default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    objects = OfferQuerySet.as_manager()

    class Meta:
        verbose_name = "oferta"
        verbose_name_plural = "ofertas"
        ordering = ["-created_at"]

    def __str__(self):
        return f"-{self.discount_percent}% {self.part}"
