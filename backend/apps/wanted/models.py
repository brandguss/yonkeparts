"""
«Busco esta pieza»: el comprador pide una pieza que no encontró y los yonkes de su zona le responden
con precio. Así funcionan hoy los grupos de WhatsApp de yonkes, y sirve aunque el catálogo esté vacío.
"""
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.common.models import TimeStampedModel

DAYS_OPEN = 15


def default_expiry():
    return timezone.now() + timedelta(days=DAYS_OPEN)


class PartRequest(TimeStampedModel):
    class Status(models.TextChoices):
        OPEN = "abierta", "Abierta"
        FOUND = "conseguida", "Ya la conseguí"
        CLOSED = "cerrada", "Cerrada"
        EXPIRED = "vencida", "Vencida"

    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="part_requests")
    title = models.CharField("qué pieza buscas", max_length=120)
    make = models.ForeignKey("catalog.Make", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    vehicle_model = models.CharField("modelo", max_length=60, blank=True)
    year = models.PositiveSmallIntegerField("año", null=True, blank=True)
    category = models.ForeignKey("catalog.Category", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    details = models.CharField("detalles", max_length=500, blank=True, help_text="Lado, motor, color, número de parte…")
    image = models.ImageField(upload_to="wanted/%Y/%m/", blank=True, null=True)
    state = models.CharField(max_length=40)
    city = models.CharField(max_length=80)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN, db_index=True)
    expires_at = models.DateTimeField(default=default_expiry)
    chosen = models.ForeignKey("RequestResponse", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    notified_sellers = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "pieza buscada"
        verbose_name_plural = "piezas buscadas"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "state", "-created_at"])]

    def __str__(self):
        return f"{self.title} ({self.city})"

    @property
    def vehicle_label(self):
        bits = [self.make.name if self.make_id else "", self.vehicle_model, str(self.year or "")]
        return " ".join(b for b in bits if b)

    @property
    def is_open(self):
        return self.status == self.Status.OPEN and self.expires_at > timezone.now()


class RequestResponse(TimeStampedModel):
    """Respuesta de un vendedor: «la tengo», con precio y, si quiere, la publicación."""

    request = models.ForeignKey(PartRequest, on_delete=models.CASCADE, related_name="responses")
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="request_responses")
    store = models.ForeignKey("stores.Store", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    part = models.ForeignKey("catalog.Part", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    price = models.DecimalField("precio", max_digits=10, decimal_places=2)
    condition = models.CharField("estado", max_length=15, default="usado")
    message = models.CharField("mensaje", max_length=300, blank=True)

    class Meta:
        verbose_name = "respuesta a pieza buscada"
        verbose_name_plural = "respuestas a piezas buscadas"
        ordering = ["price", "created_at"]
        constraints = [models.UniqueConstraint(fields=["request", "seller"], name="one_response_per_seller")]

    def __str__(self):
        return f"{self.seller} → {self.request} (${self.price})"
