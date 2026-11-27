"""Tiendas: un usuario puede tener una o varias; cada tienda agrupa sus propias piezas."""
from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel
from apps.common.utils import unique_slugify


class Store(TimeStampedModel):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="stores", verbose_name="dueño"
    )
    name = models.CharField("nombre", max_length=80)
    slug = models.SlugField(max_length=70, unique=True, blank=True)
    description = models.TextField("descripción", blank=True)
    logo = models.ImageField(upload_to="stores/logos/%Y/%m/", blank=True, null=True)
    banner = models.ImageField(upload_to="stores/banners/%Y/%m/", blank=True, null=True)
    phone = models.CharField("teléfono", max_length=20, blank=True)
    whatsapp = models.CharField(max_length=20, blank=True)
    email = models.EmailField("correo de contacto", blank=True)
    address = models.ForeignKey(
        "accounts.Address",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stores",
        verbose_name="dirección",
    )
    is_verified = models.BooleanField("verificada", default=False)
    is_official = models.BooleanField(
        "oficial", default=False, help_text="Tienda oficial de YonkeParts (administración)."
    )
    is_active = models.BooleanField("activa", default=True)

    class Meta:
        verbose_name = "tienda"
        verbose_name_plural = "tiendas"
        ordering = ["-is_official", "-is_verified", "name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slugify(self, self.name)
        super().save(*args, **kwargs)
