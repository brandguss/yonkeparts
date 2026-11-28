"""Avisa al arrancar en producción si los datos legales siguen siendo los de ejemplo."""
from django.conf import settings
from django.core.checks import Warning, register

EXAMPLE_VALUES = {"PHONE": "656 000 0000", "NAME": "YonkeParts", "ADDRESS": "Ciudad Juárez, Chihuahua, México"}


@register(deploy=True)
def legal_data_is_real(app_configs, **kwargs):
    pending = [key for key, example in EXAMPLE_VALUES.items() if settings.LEGAL.get(key) == example]
    if not pending:
        return []
    return [
        Warning(
            "Los Términos y el Aviso de Privacidad todavía muestran datos de ejemplo: "
            + ", ".join(f"LEGAL_{k}" for k in pending) + ".",
            hint="Pon la razón social, el domicilio y el teléfono reales en backend/.env antes de abrir el sitio.",
            id="yonkeparts.W001",
        )
    ]
