"""Publica la versión 1.6: precio de la publicidad por tráfico de la ciudad y tarifa del Pago protegido."""
from datetime import date
from pathlib import Path

from django.db import migrations

CONTENT_DIR = Path(__file__).resolve().parent.parent / "content" / "v1.6"

DOCS = [
    ("terminos", "Términos y Condiciones de Uso",
     "Novedades de la versión 1.6: el precio de la publicidad depende del tráfico de cada ciudad (lanzamiento, "
     "crecimiento y normal), se avisa 7 días antes de que suba y queda fijo al pagar. La tarifa del Pago protegido "
     "pasa a 6% con mínimo de $25."),
    ("privacidad", "Aviso de Privacidad Integral",
     "Versión 1.6: contamos de forma anónima las visitas al inicio de cada ciudad y las veces que aparece cada "
     "anuncio, para fijar el precio de la publicidad y dar reportes a los anunciantes."),
]


def publish(apps, schema_editor):
    LegalDocument = apps.get_model("legal", "LegalDocument")
    for kind, title, summary in DOCS:
        LegalDocument.objects.filter(kind=kind, is_current=True).update(is_current=False)
        LegalDocument.objects.update_or_create(
            kind=kind, version="1.6",
            defaults={"title": title, "summary": summary, "content": (CONTENT_DIR / f"{kind}.md").read_text(encoding="utf-8"),
                      "effective_date": date(2026, 11, 28), "is_current": True},
        )


def unpublish(apps, schema_editor):
    LegalDocument = apps.get_model("legal", "LegalDocument")
    LegalDocument.objects.filter(version="1.6").delete()
    LegalDocument.objects.filter(version="1.5").update(is_current=True)


class Migration(migrations.Migration):
    dependencies = [("legal", "0007_publish_v1_5")]
    operations = [migrations.RunPython(publish, unpublish)]
