"""
Equipos de tienda: el dueño afilia usuarios como empleados (o "champions") con privilegios.
Un usuario puede trabajar en varias tiendas, de uno o varios dueños.
"""
from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel


class StoreMember(TimeStampedModel):
    class Status(models.TextChoices):
        INVITED = "invitado", "Invitación pendiente"
        ACTIVE = "activo", "Activo"
        INACTIVE = "baja", "Dado de baja"
        DECLINED = "rechazado", "Rechazó la invitación"

    # Privilegios disponibles (el dueño siempre los tiene todos)
    PERMISSIONS = {
        "can_manage_orders": "Atender pedidos (alistar, marcar listo y entregar)",
        "can_assign_orders": "Asignar pedidos a otros miembros del equipo",
        "can_manage_parts": "Publicar y editar piezas de la tienda",
        "can_view_finances": "Ver ventas, comisiones y ganancias",
        "can_cancel_orders": "Cancelar pedidos (con reembolso)",
    }

    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    title = models.CharField("puesto", max_length=60, default="Empleado", help_text="Ej. Encargado de motores, Mostrador")
    is_champion = models.BooleanField(
        "champion", default=False, help_text="Se muestra en la página pública de la tienda como experto del equipo."
    )
    specialty = models.CharField("especialidad", max_length=80, blank=True, help_text="Ej. Transmisiones automáticas")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.INVITED, db_index=True)
    can_manage_orders = models.BooleanField(default=True)
    can_assign_orders = models.BooleanField(default=False)
    can_manage_parts = models.BooleanField(default=False)
    can_view_finances = models.BooleanField(default=False)
    can_cancel_orders = models.BooleanField(default=False)
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    joined_at = models.DateTimeField(null=True, blank=True)
    left_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "miembro del equipo"
        verbose_name_plural = "equipo de tiendas"
        ordering = ["store", "-is_champion", "user__username"]
        constraints = [models.UniqueConstraint(fields=["store", "user"], name="unique_store_member")]

    def __str__(self):
        return f"{self.user} en {self.store} ({self.get_status_display()})"

    @property
    def permissions(self):
        return {key: getattr(self, key) for key in self.PERMISSIONS}
