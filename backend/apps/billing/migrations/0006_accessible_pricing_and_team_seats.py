"""
Precios accesibles frente a la competencia (nov 2026) y lugares de equipo por plan.
Referencias: Tiendanube Básico $149/mes y Tiendanube $374/mes; Mercado Libre cobra 8%–16% (Clásica)
más cargo fijo por unidad y publica autos gratis.
"""
from decimal import Decimal

from django.db import migrations

PLANS = {
    "gratis": {"price_monthly": Decimal("0"), "commission_percent": Decimal("8"), "max_active_parts": 15,
               "max_stores": 1, "max_vehicle_listings": 1, "max_staff": 1, "monthly_boosts": 0},
    "pro": {"price_monthly": Decimal("199"), "commission_percent": Decimal("5"), "max_active_parts": 200,
            "max_stores": 3, "max_vehicle_listings": 5, "max_staff": 3, "monthly_boosts": 5,
            "tagline": "Para talleres y vendedores que publican seguido, con un pequeño equipo."},
    "yonke": {"price_monthly": Decimal("549"), "commission_percent": Decimal("3.5"), "max_active_parts": None,
              "max_stores": 10, "max_vehicle_listings": 30, "max_staff": 15, "monthly_boosts": 20,
              "tagline": "Para yonkes con inventario grande, varias sucursales y equipo de trabajo."},
}


def apply(apps, schema_editor):
    Plan = apps.get_model("billing", "Plan")
    for code, values in PLANS.items():
        Plan.objects.filter(code=code).update(**values)


class Migration(migrations.Migration):
    dependencies = [("billing", "0005_plan_max_staff")]
    operations = [migrations.RunPython(apply, migrations.RunPython.noop)]
