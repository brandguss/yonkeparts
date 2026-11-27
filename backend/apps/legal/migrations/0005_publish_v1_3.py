"""Publica la versión 1.3 de Términos y Aviso de Privacidad (modelo de anuncios y Pago protegido)."""
from datetime import date
from pathlib import Path

from django.db import migrations

CONTENT_DIR = Path(__file__).resolve().parent.parent / "content" / "v1.3"

DOCS = [
    ("terminos", "Términos y Condiciones de Uso",
     "Novedades de la versión 1.3: YonkeParts pasa a ser una plataforma de anuncios sin comisión por venta. Puedes "
     "comprar por contacto directo con el vendedor o, si él lo activa, con Pago protegido (con una tarifa para el comprador)."),
    ("privacidad", "Aviso de Privacidad Integral",
     "Novedades de la versión 1.3: registramos de forma anónima las vistas y los contactos a cada publicación para "
     "darle estadísticas al vendedor. El vendedor solo ve totales, no quién eres."),
]


def publish(apps, schema_editor):
    LegalDocument = apps.get_model("legal", "LegalDocument")
    for kind, title, summary in DOCS:
        LegalDocument.objects.filter(kind=kind, is_current=True).update(is_current=False)
        LegalDocument.objects.update_or_create(
            kind=kind, version="1.3",
            defaults={"title": title, "summary": summary, "content": (CONTENT_DIR / f"{kind}.md").read_text(encoding="utf-8"),
                      "effective_date": date(2026, 11, 27), "is_current": True},
        )


def unpublish(apps, schema_editor):
    LegalDocument = apps.get_model("legal", "LegalDocument")
    LegalDocument.objects.filter(version="1.3").delete()
    LegalDocument.objects.filter(version="1.2").update(is_current=True)


class Migration(migrations.Migration):
    dependencies = [("legal", "0004_publish_v1_2")]
    operations = [migrations.RunPython(publish, unpublish)]
