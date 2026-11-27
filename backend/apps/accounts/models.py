"""Usuario personalizado con roles y direcciones reutilizables."""
from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower

from apps.common.constants import MX_STATES


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrador"
        MODERATOR = "moderator", "Moderador"
        USER = "user", "Usuario"

    email = models.EmailField("correo electrónico", unique=True)
    role = models.CharField("rol", max_length=20, choices=Role.choices, default=Role.USER)
    phone = models.CharField("teléfono", max_length=20, blank=True)
    whatsapp = models.CharField(
        "WhatsApp", max_length=20, blank=True, help_text="Si lo llenas, aparece un botón de WhatsApp en tus publicaciones."
    )
    avatar = models.ImageField("foto de perfil", upload_to="avatars/%Y/%m/", blank=True, null=True)
    is_verified = models.BooleanField(
        "verificado", default=False, help_text="Insignia de vendedor verificado (la otorga el admin)."
    )
    # Finalidad secundaria del Aviso de Privacidad: recibir promociones (se puede revocar)
    marketing_opt_in = models.BooleanField("acepta promociones", default=False)
    marketing_opt_in_at = models.DateTimeField(null=True, blank=True)
    # Para vendedores particulares (sin tienda): acepta pago protegido en la app
    accepts_online_payment = models.BooleanField("acepta pago protegido", default=False)
    # Identificador único de Google ("sub") para el login con Google
    google_sub = models.CharField(max_length=255, unique=True, null=True, blank=True)

    REQUIRED_FIELDS = ["email"]

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"
        constraints = [
            # Usuario y correo únicos sin importar mayúsculas/minúsculas
            models.UniqueConstraint(Lower("username"), name="unique_username_ci"),
            models.UniqueConstraint(Lower("email"), name="unique_email_ci"),
        ]

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        if self.is_superuser:
            self.role = self.Role.ADMIN
        # Los administradores pueden entrar al /admin de Django
        self.is_staff = self.is_superuser or self.role == self.Role.ADMIN
        super().save(*args, **kwargs)

    @property
    def is_admin_role(self):
        return self.is_superuser or self.role == self.Role.ADMIN

    @property
    def is_moderator_role(self):
        return self.is_admin_role or self.role == self.Role.MODERATOR

    @property
    def display_name(self):
        return self.get_full_name() or self.username


class Address(models.Model):
    """Dirección guardada del usuario (dónde tiene sus piezas). Se reutiliza al publicar."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="addresses")
    label = models.CharField("nombre", max_length=60, default="Principal")
    state = models.CharField("estado", max_length=40, choices=MX_STATES)
    city = models.CharField("ciudad / municipio", max_length=80)
    neighborhood = models.CharField("colonia", max_length=120, blank=True)
    street = models.CharField("calle y número", max_length=160, blank=True)
    postal_code = models.CharField(
        "código postal",
        max_length=5,
        blank=True,
        validators=[RegexValidator(r"^\d{5}$", "El código postal debe tener 5 dígitos.")],
    )
    references = models.CharField("referencias", max_length=200, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "dirección"
        verbose_name_plural = "direcciones"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.label} – {self.city}, {self.state}"

    @property
    def full_text(self):
        parts = [self.street, self.neighborhood, self.city, self.state]
        text = ", ".join(p for p in parts if p)
        if self.postal_code:
            text += f", C.P. {self.postal_code}"
        if self.references:
            text += f" ({self.references})"
        return text
