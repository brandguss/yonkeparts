"""Formatos y ciudades iniciales (se editan en /django-admin/)."""
from decimal import Decimal

from django.db import migrations

FORMATS = [
    {"code": "banner", "name": "Banner principal", "order": 1, "price_week": Decimal("349"), "slots_per_city": 4, "max_per_seller": 1,
     "min_width": 1600, "min_height": 600, "description": "En el carrusel grande del inicio, rotando con máximo 3 anuncios más."},
    {"code": "cuadro", "name": "Cuadro patrocinado", "order": 2, "price_week": Decimal("129"), "slots_per_city": 6, "max_per_seller": 2,
     "min_width": 800, "min_height": 800, "description": "En la fila de cuadros del inicio, junto a otros 2 (rotan entre 6)."},
]
CITIES = [("Chihuahua", "Ciudad Juárez"), ("Chihuahua", "Chihuahua")]


def seed(apps, schema_editor):
    from apps.ads.models import city_key

    AdFormat = apps.get_model("ads", "AdFormat")
    AdCity = apps.get_model("ads", "AdCity")
    for f in FORMATS:
        AdFormat.objects.update_or_create(code=f["code"], defaults=f)
    for state, city in CITIES:
        AdCity.objects.get_or_create(key=city_key(state, city), defaults={"state": state, "city": city, "is_open": True})


class Migration(migrations.Migration):
    dependencies = [("ads", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
