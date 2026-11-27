"""Publica la versión 1.2 de Términos y Aviso de Privacidad (equipos de tienda)."""
from datetime import date
from pathlib import Path

from django.db import migrations

CONTENT_DIR = Path(__file__).resolve().parent.parent / "content" / "v1.2"

DOCS = [
    ("terminos", "Términos y Condiciones de Uso",
     "Novedades de la versión 1.2: los dueños de tiendas pueden formar equipos de trabajo (empleados y champions) con "
     "privilegios, asignar pedidos y dar de alta o baja. El dueño responde por las acciones de su equipo."),
    ("privacidad", "Aviso de Privacidad Integral",
     "Novedades de la versión 1.2: los empleados autorizados de una tienda pueden ver los datos de tu pedido para "
     "atenderlo, y si trabajas en una tienda, el dueño ve tu puesto y tus métricas de trabajo."),
]


def publish(apps, schema_editor):
    LegalDocument = apps.get_model("legal", "LegalDocument")
    for kind, title, summary in DOCS:
        LegalDocument.objects.filter(kind=kind, is_current=True).update(is_current=False)
        LegalDocument.objects.update_or_create(
            kind=kind, version="1.2",
            defaults={"title": title, "summary": summary, "content": (CONTENT_DIR / f"{kind}.md").read_text(encoding="utf-8"),
                      "effective_date": date(2026, 11, 27), "is_current": True},
        )


def unpublish(apps, schema_editor):
    LegalDocument = apps.get_model("legal", "LegalDocument")
    LegalDocument.objects.filter(version="1.2").delete()
    LegalDocument.objects.filter(version="1.1").update(is_current=True)


class Migration(migrations.Migration):
    dependencies = [("legal", "0003_publish_v1_1")]
    operations = [migrations.RunPython(publish, unpublish)]
