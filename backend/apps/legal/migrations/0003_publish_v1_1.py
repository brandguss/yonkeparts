"""
Publica la versión 1.1 de los Términos y del Aviso de Privacidad
(clasificados de autos, Mi garage, notificaciones por correo y alertas).
Al quedar vigente, cada usuario deberá aceptarla de nuevo al entrar.
"""
from datetime import date
from pathlib import Path

from django.db import migrations

CONTENT_DIR = Path(__file__).resolve().parent.parent / "content" / "v1.1"

DOCS = [
    (
        "terminos",
        "Términos y Condiciones de Uso",
        "Novedades de la versión 1.1: agregamos los clasificados de autos (son solo anuncios; la compraventa la "
        "formalizan comprador y vendedor), Mi garage (la compatibilidad es orientativa) y las notificaciones por "
        "correo y alertas de búsqueda.",
    ),
    (
        "privacidad",
        "Aviso de Privacidad Integral",
        "Novedades de la versión 1.1: ahora tratamos los datos de los autos de tu garage (el NIV es opcional y privado), "
        "tus anuncios de autos, tus alertas de búsqueda y tus preferencias de notificación. Puedes elegir qué correos "
        "recibir.",
    ),
]


def publish(apps, schema_editor):
    LegalDocument = apps.get_model("legal", "LegalDocument")
    for kind, title, summary in DOCS:
        LegalDocument.objects.filter(kind=kind, is_current=True).update(is_current=False)
        LegalDocument.objects.update_or_create(
            kind=kind,
            version="1.1",
            defaults={
                "title": title,
                "summary": summary,
                "content": (CONTENT_DIR / f"{kind}.md").read_text(encoding="utf-8"),
                "effective_date": date(2026, 11, 27),
                "is_current": True,
            },
        )


def unpublish(apps, schema_editor):
    LegalDocument = apps.get_model("legal", "LegalDocument")
    LegalDocument.objects.filter(version="1.1").delete()
    LegalDocument.objects.filter(version="1.0", kind__in=["terminos", "privacidad"]).update(is_current=True)


class Migration(migrations.Migration):
    dependencies = [("legal", "0002_seed_documents")]
    operations = [migrations.RunPython(publish, unpublish)]
