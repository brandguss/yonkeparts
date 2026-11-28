"""Precios por nivel de tráfico de la ciudad (se editan en /django-admin/ → Formatos de anuncio)."""
from decimal import Decimal

from django.db import migrations
from django.utils import timezone

# (lanzamiento, crecimiento, normal) por semana
PRICES = {
    "banner": (Decimal("149"), Decimal("249"), Decimal("349")),
    "cuadro": (Decimal("59"), Decimal("89"), Decimal("129")),
}


def set_prices(apps, schema_editor):
    AdFormat = apps.get_model("ads", "AdFormat")
    AdCity = apps.get_model("ads", "AdCity")
    for code, (launch, growth, normal) in PRICES.items():
        AdFormat.objects.filter(code=code).update(price_launch=launch, price_growth=growth, price_week=normal)
    # Todas las ciudades empiezan con precio de lanzamiento
    AdCity.objects.update(price_tier="lanzamiento", tier_since=timezone.localdate())


class Migration(migrations.Migration):
    dependencies = [("ads", "0003_price_tiers")]
    operations = [migrations.RunPython(set_prices, migrations.RunPython.noop)]
