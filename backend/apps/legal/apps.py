from django.apps import AppConfig


class LegalConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.legal"
    label = "legal"
    verbose_name = "Legal y privacidad"

    def ready(self):
        from . import checks  # noqa: F401  Registra el aviso de datos legales de ejemplo
