"""Notificaciones en la app, preferencias de correo y alertas de búsqueda."""
from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


class Notification(models.Model):
    class Kind(models.TextChoices):
        PURCHASE = "compra", "Mis compras"
        SALE = "venta", "Mis ventas"
        ALERT = "alerta", "Alerta de búsqueda"
        FOLLOW = "seguido", "Tiendas y vendedores que sigo"
        ACCOUNT = "cuenta", "Cuenta y privacidad"
        PLAN = "plan", "Mi plan"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    title = models.CharField(max_length=150)
    body = models.CharField(max_length=300, blank=True)
    link = models.CharField(max_length=300, blank=True, help_text="Ruta interna del frontend, ej. /pedidos/YP-XXXX")
    icon = models.CharField(max_length=40, default="fa-bell")
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "notificación"
        verbose_name_plural = "notificaciones"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "is_read", "-created_at"])]

    def __str__(self):
        return f"{self.user} · {self.title}"


class NotificationPreference(models.Model):
    """Qué correos quiere recibir el usuario. Las notificaciones en la app siempre llegan."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_prefs")
    email_purchases = models.BooleanField("correos de mis compras (ticket, estatus, QR y código)", default=True)
    email_sales = models.BooleanField("correos de mis ventas", default=True)
    email_alerts = models.BooleanField("correos de alertas de búsqueda", default=True)
    email_monthly = models.BooleanField("reporte mensual", default=True)
    email_follows = models.BooleanField("novedades de tiendas que sigo", default=False)

    class Meta:
        verbose_name = "preferencias de notificación"
        verbose_name_plural = "preferencias de notificación"

    @classmethod
    def for_user(cls, user):
        prefs, _ = cls.objects.get_or_create(user=user)
        return prefs


class SavedSearch(TimeStampedModel):
    """Alerta: avisar cuando se publique una pieza que coincida con estos filtros."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_searches")
    name = models.CharField("nombre", max_length=80)
    params = models.JSONField("filtros", default=dict)
    notify_email = models.BooleanField("avisar por correo", default=True)
    is_active = models.BooleanField(default=True)
    matches_count = models.PositiveIntegerField(default=0)
    last_match_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "alerta de búsqueda"
        verbose_name_plural = "alertas de búsqueda"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} · {self.name}"
