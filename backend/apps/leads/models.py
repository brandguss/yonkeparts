"""
Contactos (leads): vistas, clics a WhatsApp, llamadas y "cómo llegar".
Con el modelo de anuncios, son la prueba del valor que YonkeParts le da al vendedor.
No se guarda la IP: solo un hash diario que no permite identificar a la persona.
"""
from django.conf import settings
from django.db import models


class LeadEvent(models.Model):
    class Kind(models.TextChoices):
        VIEW = "vista", "Vista"
        WHATSAPP = "whatsapp", "WhatsApp"
        CALL = "llamada", "Llamada"
        DIRECTIONS = "como_llegar", "Cómo llegar"
        SHARE = "compartir", "Compartir"

    CONTACT_KINDS = [Kind.WHATSAPP, Kind.CALL, Kind.DIRECTIONS]

    kind = models.CharField(max_length=15, choices=Kind.choices)
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="leads_received")
    part = models.ForeignKey("catalog.Part", on_delete=models.CASCADE, null=True, blank=True, related_name="leads")
    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, null=True, blank=True, related_name="leads")
    vehicle = models.ForeignKey("vehicles.VehicleListing", on_delete=models.CASCADE, null=True, blank=True, related_name="leads")
    bundle = models.ForeignKey("catalog.Bundle", on_delete=models.CASCADE, null=True, blank=True, related_name="leads")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    visitor = models.CharField(max_length=64, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "contacto"
        verbose_name_plural = "contactos"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["seller", "kind", "created_at"])]

    def __str__(self):
        return f"{self.get_kind_display()} → {self.seller}"
