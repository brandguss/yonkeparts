"""Carga categorías y marcas base. Es idempotente (se puede correr varias veces)."""
from django.core.management.base import BaseCommand
from django.utils.text import slugify

from apps.catalog.models import Category, Make

CATEGORIES = [
    ("Motor", "fa-gears"),
    ("Transmisión", "fa-gear"),
    ("Suspensión", "fa-arrows-up-down"),
    ("Frenos", "fa-circle-stop"),
    ("Carrocería", "fa-car-side"),
    ("Sistema eléctrico", "fa-bolt"),
    ("Iluminación", "fa-lightbulb"),
    ("Interiores", "fa-couch"),
    ("Enfriamiento", "fa-temperature-low"),
    ("Escape", "fa-wind"),
    ("Dirección", "fa-compass"),
    ("Llantas y rines", "fa-circle-dot"),
    ("Combustible", "fa-gas-pump"),
    ("Accesorios", "fa-toolbox"),
    ("Otros", "fa-box-open"),
]

MAKES = [
    "Acura", "Audi", "BMW", "Buick", "BYD", "Cadillac", "Chevrolet", "Chirey", "Chrysler",
    "Dodge", "Fiat", "Ford", "GMC", "Honda", "Hyundai", "Infiniti", "JAC", "Jeep", "Kia",
    "Land Rover", "Lincoln", "Mazda", "Mercedes-Benz", "MG", "Mini", "Mitsubishi", "Nissan",
    "Peugeot", "Pontiac", "RAM", "Renault", "Seat", "Subaru", "Suzuki", "Tesla", "Toyota",
    "Volkswagen", "Volvo",
]


class Command(BaseCommand):
    help = "Crea categorías y marcas base del catálogo."

    def handle(self, *args, **options):
        for i, (name, icon) in enumerate(CATEGORIES):
            Category.objects.update_or_create(
                slug=slugify(name), defaults={"name": name, "icon": icon, "order": i}
            )
        for name in MAKES:
            Make.objects.get_or_create(slug=slugify(name), defaults={"name": name})
        self.stdout.write(self.style.SUCCESS(f"{len(CATEGORIES)} categorías y {len(MAKES)} marcas listas."))
