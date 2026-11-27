"""Publica la versión 1.0 de Términos, Aviso de Privacidad y Política de cookies."""
from datetime import date
from pathlib import Path

from django.db import migrations

# v1.0 queda congelada en content/v1.0 (las versiones nuevas van en su propia carpeta)
CONTENT_DIR = Path(__file__).resolve().parent.parent / "content" / "v1.0"

DOCS = [
    (
        "terminos",
        "Términos y Condiciones de Uso",
        "YonkeParts es un marketplace: cada vendedor responde por sus piezas. Pagas en línea, recoges con QR o código, "
        "y puedes cancelar sin costo antes de que el vendedor aliste la pieza. Los planes se pagan por 30 días y no se renuevan solos.",
    ),
    (
        "privacidad",
        "Aviso de Privacidad Integral",
        "Tratamos tus datos de contacto, ubicación e historial de compras para darte el servicio. No guardamos el número "
        "completo de tu tarjeta ni datos sensibles. Las promociones son opcionales. Puedes ejercer tus derechos ARCO cuando quieras.",
    ),
    (
        "cookies",
        "Política de cookies y almacenamiento local",
        "No usamos cookies de publicidad ni de rastreo; solo almacenamiento local para mantener tu sesión.",
    ),
]


def seed(apps, schema_editor):
    LegalDocument = apps.get_model("legal", "LegalDocument")
    for kind, title, summary in DOCS:
        content = (CONTENT_DIR / f"{kind}.md").read_text(encoding="utf-8")
        LegalDocument.objects.update_or_create(
            kind=kind,
            version="1.0",
            defaults={
                "title": title,
                "summary": summary,
                "content": content,
                "effective_date": date(2026, 11, 27),
                "is_current": True,
            },
        )


class Migration(migrations.Migration):
    dependencies = [("legal", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
