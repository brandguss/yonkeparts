"""Crea los 3 planes base. Los precios se pueden ajustar después en /django-admin/."""
from decimal import Decimal

from django.db import migrations

PLANS = [
    {
        "code": "gratis",
        "name": "Gratis",
        "tagline": "Para vender lo que tienes en casa o empezar a probar.",
        "price_monthly": Decimal("0"),
        "commission_percent": Decimal("8"),
        "max_active_parts": 15,
        "max_stores": 1,
        "monthly_boosts": 0,
        "has_badge": False,
        "has_stats": False,
        "order": 0,
    },
    {
        "code": "pro",
        "name": "Pro",
        "tagline": "Para talleres y vendedores que publican seguido.",
        "price_monthly": Decimal("249"),
        "commission_percent": Decimal("5"),
        "max_active_parts": 200,
        "max_stores": 3,
        "monthly_boosts": 5,
        "has_badge": True,
        "has_stats": True,
        "order": 1,
    },
    {
        "code": "yonke",
        "name": "Yonke",
        "tagline": "Para yonkes con inventario grande y varias sucursales.",
        "price_monthly": Decimal("699"),
        "commission_percent": Decimal("3.5"),
        "max_active_parts": None,
        "max_stores": 10,
        "monthly_boosts": 20,
        "has_badge": True,
        "has_stats": True,
        "order": 2,
    },
]


def seed(apps, schema_editor):
    Plan = apps.get_model("billing", "Plan")
    for data in PLANS:
        Plan.objects.update_or_create(code=data["code"], defaults=data)


class Migration(migrations.Migration):
    dependencies = [("billing", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
