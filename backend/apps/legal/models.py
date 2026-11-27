"""
Documentos legales versionados, constancia de aceptación y solicitudes de derechos ARCO
(Ley Federal de Protección de Datos Personales en Posesión de los Particulares, DOF 20-03-2025).
"""
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class LegalDocument(models.Model):
    class Kind(models.TextChoices):
        TERMS = "terminos", "Términos y Condiciones"
        PRIVACY = "privacidad", "Aviso de Privacidad"
        COOKIES = "cookies", "Política de cookies y almacenamiento"

    # Documentos que todo usuario debe aceptar expresamente para usar su cuenta
    REQUIRED_KINDS = [Kind.TERMS, Kind.PRIVACY]

    kind = models.CharField("tipo", max_length=15, choices=Kind.choices)
    version = models.CharField("versión", max_length=10)
    title = models.CharField("título", max_length=120)
    summary = models.TextField("resumen de cambios / puntos clave", blank=True)
    content = models.TextField("contenido (Markdown)")
    effective_date = models.DateField("vigente desde", default=timezone.localdate)
    is_current = models.BooleanField(
        "versión vigente",
        default=False,
        help_text="Al marcar una nueva versión como vigente, los usuarios deberán aceptarla de nuevo.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "documento legal"
        verbose_name_plural = "documentos legales"
        ordering = ["kind", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["kind", "version"], name="unique_legal_version"),
            models.UniqueConstraint(
                fields=["kind"], condition=models.Q(is_current=True), name="one_current_legal_doc"
            ),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} v{self.version}"

    def save(self, *args, **kwargs):
        # Solo una versión vigente por tipo
        if self.is_current:
            LegalDocument.objects.filter(kind=self.kind, is_current=True).exclude(pk=self.pk).update(is_current=False)
        super().save(*args, **kwargs)


class Consent(models.Model):
    """Constancia de que un usuario aceptó una versión concreta de un documento."""

    class Method(models.TextChoices):
        SIGNUP = "registro", "Registro"
        UPDATE = "actualizacion", "Aceptación de nueva versión"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="consents")
    document = models.ForeignKey(LegalDocument, on_delete=models.PROTECT, related_name="consents")
    method = models.CharField(max_length=15, choices=Method.choices)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True)
    accepted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "consentimiento"
        verbose_name_plural = "consentimientos"
        ordering = ["-accepted_at"]
        constraints = [models.UniqueConstraint(fields=["user", "document"], name="unique_user_document_consent")]


def add_business_days(start, days):
    """Suma días hábiles (lunes a viernes). La ley cuenta los plazos ARCO en días hábiles."""
    current = start
    while days > 0:
        current += timedelta(days=1)
        if current.weekday() < 5:
            days -= 1
    return current


class ArcoRequest(models.Model):
    """Solicitud de Acceso, Rectificación, Cancelación u Oposición (y revocación del consentimiento)."""

    class Right(models.TextChoices):
        ACCESS = "acceso", "Acceso: saber qué datos tienen de mí"
        RECTIFY = "rectificacion", "Rectificación: corregir mis datos"
        CANCEL = "cancelacion", "Cancelación: eliminar mis datos / cuenta"
        OPPOSE = "oposicion", "Oposición: que no usen mis datos para cierto fin"
        REVOKE = "revocacion", "Revocar mi consentimiento"

    class Status(models.TextChoices):
        RECEIVED = "recibida", "Recibida"
        IN_PROCESS = "en_proceso", "En proceso"
        RESOLVED = "atendida", "Atendida"
        REJECTED = "improcedente", "Improcedente"

    folio = models.CharField(max_length=20, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="arco_requests"
    )
    full_name = models.CharField("nombre completo", max_length=150)
    email = models.EmailField("correo para notificaciones")
    right = models.CharField("derecho", max_length=15, choices=Right.choices)
    description = models.TextField("descripción", max_length=2000)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.RECEIVED)
    response = models.TextField("respuesta", blank=True)
    due_date = models.DateField("fecha límite de respuesta")
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "solicitud ARCO"
        verbose_name_plural = "solicitudes ARCO"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.folio} · {self.get_right_display()}"

    def save(self, *args, **kwargs):
        if not self.due_date:
            # Art. 31: 20 días (hábiles) para comunicar la respuesta
            self.due_date = add_business_days(timezone.localdate(), 20)
        if not self.folio:
            from apps.common.utils import random_code

            self.folio = random_code(8, prefix="ARCO-")
        super().save(*args, **kwargs)
