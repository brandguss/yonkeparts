"""Publica la versión 1.7: «Busco esta pieza», facturación y Pago protegido como interruptor."""
from datetime import date
from pathlib import Path

from django.db import migrations

CONTENT_DIR = Path(__file__).resolve().parent.parent / "content" / "v1.7"

DOCS = [
    ("terminos", "Términos y Condiciones de Uso",
     "Novedades de la versión 1.7: «Busco esta pieza» (pide una pieza y los yonkes de tu zona te responden), "
     "facturación de los pagos de los vendedores y la posibilidad de que el Pago protegido no esté disponible."),
    ("privacidad", "Aviso de Privacidad Integral",
     "Versión 1.7: qué datos usamos cuando pides una pieza (los vendedores solo ven tu nombre y tu ciudad) "
     "y los datos fiscales de los vendedores que piden factura."),
]


def publish(apps, schema_editor):
    LegalDocument = apps.get_model("legal", "LegalDocument")
    for kind, title, summary in DOCS:
        LegalDocument.objects.filter(kind=kind, is_current=True).update(is_current=False)
        LegalDocument.objects.update_or_create(
            kind=kind, version="1.7",
            defaults={"title": title, "summary": summary, "content": (CONTENT_DIR / f"{kind}.md").read_text(encoding="utf-8"),
                      "effective_date": date(2026, 11, 28), "is_current": True},
        )


def unpublish(apps, schema_editor):
    LegalDocument = apps.get_model("legal", "LegalDocument")
    LegalDocument.objects.filter(version="1.7").delete()
    LegalDocument.objects.filter(version="1.6").update(is_current=True)


class Migration(migrations.Migration):
    dependencies = [("legal", "0008_publish_v1_6")]
    operations = [migrations.RunPython(publish, unpublish)]
