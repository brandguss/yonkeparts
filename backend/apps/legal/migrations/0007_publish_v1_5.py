"""Publica la versión 1.5 de Términos y Aviso de Privacidad (publicidad de vendedores)."""
from datetime import date
from pathlib import Path

from django.db import migrations

CONTENT_DIR = Path(__file__).resolve().parent.parent / "content" / "v1.5"

DOCS = [
    ("terminos", "Términos y Condiciones de Uso",
     "Novedades de la versión 1.5: los vendedores pueden comprar anuncios por semana y por ciudad (banner principal y "
     "cuadro patrocinado). Se revisan antes de publicarse y se reembolsan si no se aprueban a tiempo."),
    ("privacidad", "Aviso de Privacidad Integral",
     "Versión 1.5 sin cambios de fondo: se publica junto con los nuevos Términos de publicidad."),
]


def publish(apps, schema_editor):
    LegalDocument = apps.get_model("legal", "LegalDocument")
    for kind, title, summary in DOCS:
        LegalDocument.objects.filter(kind=kind, is_current=True).update(is_current=False)
        LegalDocument.objects.update_or_create(
            kind=kind, version="1.5",
            defaults={"title": title, "summary": summary, "content": (CONTENT_DIR / f"{kind}.md").read_text(encoding="utf-8"),
                      "effective_date": date(2026, 11, 27), "is_current": True},
        )


def unpublish(apps, schema_editor):
    LegalDocument = apps.get_model("legal", "LegalDocument")
    LegalDocument.objects.filter(version="1.5").delete()
    LegalDocument.objects.filter(version="1.4").update(is_current=True)


class Migration(migrations.Migration):
    dependencies = [("legal", "0006_publish_v1_4")]
    operations = [migrations.RunPython(publish, unpublish)]
