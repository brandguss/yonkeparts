"""Autos anunciados a la vez por plan: Gratis 1, Pro 5, Yonke 30."""
from django.db import migrations

LIMITS = {"gratis": 1, "pro": 5, "yonke": 30}


def apply(apps, schema_editor):
    Plan = apps.get_model("billing", "Plan")
    for code, limit in LIMITS.items():
        Plan.objects.filter(code=code).update(max_vehicle_listings=limit)


class Migration(migrations.Migration):
    dependencies = [("billing", "0003_plan_max_vehicle_listings")]
    operations = [migrations.RunPython(apply, migrations.RunPython.noop)]
