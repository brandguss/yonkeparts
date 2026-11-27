"""
Modelo de anuncios (nov 2026): sin comisión por venta.
YonkeParts cobra por planes, destacados, publicidad y la tarifa opcional de Pago protegido (la paga el comprador).
Referencia: Facebook Marketplace no cobra la venta local; Mercado Libre cobra 8%–16% más cargo fijo.
"""
from decimal import Decimal

from django.db import migrations

PLANS = {
    "gratis": {"commission_percent": Decimal("0"), "max_active_parts": 25, "can_bulk_import": False, "has_stats": False,
               "tagline": "Publica gratis y recibe clientes directo a tu WhatsApp."},
    "pro": {"commission_percent": Decimal("0"), "max_active_parts": 300, "can_bulk_import": True, "has_stats": True,
            "tagline": "Para talleres y vendedores que quieren más clientes y un pequeño equipo."},
    "yonke": {"commission_percent": Decimal("0"), "max_active_parts": None, "can_bulk_import": True, "has_stats": True,
              "tagline": "Para yonkes con inventario grande, sucursales y equipo de trabajo."},
}


def apply(apps, schema_editor):
    Plan = apps.get_model("billing", "Plan")
    for code, values in PLANS.items():
        Plan.objects.filter(code=code).update(**values)


class Migration(migrations.Migration):
    dependencies = [("billing", "0007_plan_can_bulk_import")]
    operations = [migrations.RunPython(apply, migrations.RunPython.noop)]
