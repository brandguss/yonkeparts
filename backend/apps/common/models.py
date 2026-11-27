from django.db import models


class TimeStampedModel(models.Model):
    """Modelo base con fechas de creación y actualización."""

    created_at = models.DateTimeField("creado", auto_now_add=True)
    updated_at = models.DateTimeField("actualizado", auto_now=True)

    class Meta:
        abstract = True
