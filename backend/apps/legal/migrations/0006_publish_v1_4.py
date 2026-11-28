"""Publica la versión 1.4 de Términos y Aviso de Privacidad (ventas por fuera e inventario al día)."""
from datetime import date
from pathlib import Path

from django.db import migrations

CONTENT_DIR = Path(__file__).resolve().parent.parent / "content" / "v1.4"

DOCS = [
    ("terminos", "Términos y Condiciones de Uso",
     "Novedades de la versión 1.4: el vendedor registra sin costo las ventas que cierra por fuera para mantener su "
     "inventario al día; YonkeParts pregunta por piezas sin cambios y pausa las que no se confirman."),
    ("privacidad", "Aviso de Privacidad Integral",
     "Novedades de la versión 1.4: si un vendedor registra que te vendió algo por fuera y te indica como comprador, "
     "te avisamos para que lo confirmes o lo rechaces."),
]


def publish(apps, schema_editor):
    LegalDocument = apps.get_model("legal", "LegalDocument")
    for kind, title, summary in DOCS:
        LegalDocument.objects.filter(kind=kind, is_current=True).update(is_current=False)
        LegalDocument.objects.update_or_create(
            kind=kind, version="1.4",
            defaults={"title": title, "summary": summary, "content": (CONTENT_DIR / f"{kind}.md").read_text(encoding="utf-8"),
                      "effective_date": date(2026, 11, 27), "is_current": True},
        )


def unpublish(apps, schema_editor):
    LegalDocument = apps.get_model("legal", "LegalDocument")
    LegalDocument.objects.filter(version="1.4").delete()
    LegalDocument.objects.filter(version="1.3").update(is_current=True)


class Migration(migrations.Migration):
    dependencies = [("legal", "0005_publish_v1_3")]
    operations = [migrations.RunPython(publish, unpublish)]
