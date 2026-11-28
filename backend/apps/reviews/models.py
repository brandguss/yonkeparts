"""Calificaciones (1–5 estrellas) y reportes que modera el admin."""
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.common.models import TimeStampedModel


class Review(TimeStampedModel):
    part = models.ForeignKey("catalog.Part", on_delete=models.CASCADE, related_name="reviews")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(
        "estrellas", validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField("comentario", max_length=1000, blank=True)
    verified_purchase = models.BooleanField("compra verificada", default=False)
    # Venta por fuera que el vendedor registró y el comprador confirmó (sin pago en la app)
    direct_deal = models.BooleanField("trato directo confirmado", default=False)
    is_visible = models.BooleanField("visible", default=True)

    class Meta:
        verbose_name = "calificación"
        verbose_name_plural = "calificaciones"
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["part", "author"], name="one_review_per_part")]

    def __str__(self):
        return f"{self.rating}★ {self.part} por {self.author}"


class Report(TimeStampedModel):
    class Target(models.TextChoices):
        PART = "part", "Pieza"
        STORE = "store", "Tienda"
        USER = "user", "Usuario"
        REVIEW = "review", "Calificación"
        VEHICLE = "vehicle", "Auto en venta"

    class Reason(models.TextChoices):
        FRAUD = "fraude", "Posible fraude"
        FAKE = "pieza_falsa", "Pieza falsa o robada"
        MISLEADING = "info_enganosa", "Información engañosa"
        INAPPROPRIATE = "inapropiado", "Contenido inapropiado"
        SPAM = "spam", "Spam"
        OTHER = "otro", "Otro"

    class Status(models.TextChoices):
        OPEN = "abierto", "Abierto"
        IN_REVIEW = "en_revision", "En revisión"
        RESOLVED = "resuelto", "Resuelto"
        DISMISSED = "descartado", "Descartado"

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reports_made")
    target_type = models.CharField(max_length=10, choices=Target.choices)
    part = models.ForeignKey("catalog.Part", on_delete=models.SET_NULL, null=True, blank=True, related_name="reports")
    store = models.ForeignKey("stores.Store", on_delete=models.SET_NULL, null=True, blank=True, related_name="reports")
    reported_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reports_received"
    )
    review = models.ForeignKey(Review, on_delete=models.SET_NULL, null=True, blank=True, related_name="reports")
    vehicle = models.ForeignKey(
        "vehicles.VehicleListing", on_delete=models.SET_NULL, null=True, blank=True, related_name="reports"
    )
    reason = models.CharField("motivo", max_length=20, choices=Reason.choices)
    description = models.TextField("detalle", max_length=1000, blank=True)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.OPEN, db_index=True)
    resolution_note = models.CharField("nota de resolución", max_length=300, blank=True)
    resolution_action = models.CharField(max_length=20, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "reporte"
        verbose_name_plural = "reportes"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Reporte {self.pk} ({self.get_reason_display()})"
