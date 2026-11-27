from django.contrib import admin

from .models import ArcoRequest, Consent, LegalDocument


@admin.register(LegalDocument)
class LegalDocumentAdmin(admin.ModelAdmin):
    list_display = ("kind", "version", "title", "effective_date", "is_current")
    list_filter = ("kind", "is_current")
    # Contenido en Markdown. Variables disponibles: {{razon_social}}, {{domicilio}}, {{correo_privacidad}},
    # {{correo_soporte}}, {{telefono}}, {{sitio}}, {{jurisdiccion}}.
    # Publicar una versión nueva como vigente obliga a todos a aceptarla de nuevo al entrar.


@admin.register(Consent)
class ConsentAdmin(admin.ModelAdmin):
    list_display = ("user", "document", "method", "accepted_at", "ip_address")
    list_filter = ("document", "method")
    search_fields = ("user__username", "user__email")
    readonly_fields = ("user", "document", "method", "ip_address", "user_agent", "accepted_at")

    def has_add_permission(self, request):
        return False  # Las constancias solo las genera el sistema

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(ArcoRequest)
class ArcoRequestAdmin(admin.ModelAdmin):
    list_display = ("folio", "right", "full_name", "email", "status", "due_date", "created_at")
    list_filter = ("status", "right")
    search_fields = ("folio", "email", "full_name")
