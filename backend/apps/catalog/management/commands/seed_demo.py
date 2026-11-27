"""
Datos de demostración: admin con tienda oficial, un vendedor con tienda, un comprador,
piezas, ofertas y un banner. SOLO para desarrollo/pruebas.

    python manage.py seed_demo --password "Demo12345!"
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import Address
from apps.catalog.models import Category, Make, Part
from apps.marketing.models import Banner, Offer
from apps.stores.models import Store

User = get_user_model()

PARTS = [
    # (título, categoría, marca, modelo, desde, hasta, condición, precio, ¿tienda?)
    ("Alternador 90A original", "sistema-electrico", "nissan", "Tsuru", 1992, 2017, "usado", "1450", True),
    ("Faro delantero izquierdo", "iluminacion", "volkswagen", "Jetta A4", 1999, 2015, "usado", "980", True),
    ("Marcha (motor de arranque)", "sistema-electrico", "chevrolet", "Aveo", 2008, 2017, "reconstruido", "1250", True),
    ("Radiador de aluminio", "enfriamiento", "honda", "Civic", 2006, 2011, "nuevo", "2100", False),
    ("Juego de balatas delanteras", "frenos", "toyota", "Corolla", 2009, 2019, "nuevo", "650", False),
    ("Transmisión automática completa", "transmision", "ford", "Focus", 2012, 2018, "usado", "14500", True),
    ("Puerta trasera derecha", "carroceria", "nissan", "Versa", 2012, 2019, "usado", "2300", True),
    ("Amortiguadores traseros (par)", "suspension", "mazda", "Mazda 3", 2010, 2018, "nuevo", "1700", False),
    ("Computadora de motor (ECU)", "sistema-electrico", "dodge", "Neon", 2000, 2005, "usado", "3200", True),
    ("Rines 15\" (juego de 4)", "llantas-y-rines", "volkswagen", "Vento", 2014, 2022, "usado", "4800", False),
    ("Espejo lateral eléctrico", "carroceria", "kia", "Rio", 2018, 2023, "usado", "890", True),
    ("Bomba de gasolina", "combustible", "chevrolet", "Silverado", 2007, 2013, "nuevo", "1950", True),
]


class Command(BaseCommand):
    help = "Crea usuarios, tiendas y piezas de demostración."

    def add_arguments(self, parser):
        parser.add_argument("--password", default="Demo12345!")

    def handle(self, *args, **options):
        call_command("seed_catalog")
        pwd = options["password"]

        admin = self._user("admin", "admin@yonkeparts.mx", pwd, role=User.Role.ADMIN, superuser=True)
        seller = self._user("vendedor", "vendedor@yonkeparts.mx", pwd)
        self._user("comprador", "comprador@yonkeparts.mx", pwd)

        admin_addr, _ = Address.objects.get_or_create(
            user=admin, label="Bodega central",
            defaults={"state": "Chihuahua", "city": "Ciudad Juárez", "neighborhood": "Centro",
                      "street": "Av. 16 de Septiembre 100", "postal_code": "32000"},
        )
        seller_addr, _ = Address.objects.get_or_create(
            user=seller, label="Yonke",
            defaults={"state": "Chihuahua", "city": "Ciudad Juárez", "neighborhood": "Salvárcar",
                      "street": "Calle Ejemplo 245", "postal_code": "32599"},
        )
        official, _ = Store.objects.get_or_create(
            owner=admin, name="YonkeParts Oficial",
            defaults={"description": "Tienda oficial con ofertas y piezas verificadas.",
                      "address": admin_addr, "is_official": True, "is_verified": True},
        )
        seller_store, _ = Store.objects.get_or_create(
            owner=seller, name="Yonke El Güero",
            defaults={"description": "Piezas usadas garantizadas.", "address": seller_addr, "is_verified": True},
        )

        created = 0
        for i, (title, cat, make, model, y1, y2, cond, price, in_store) in enumerate(PARTS):
            owner, store, addr = (admin, official, admin_addr) if i % 4 == 0 else (seller, seller_store, seller_addr)
            part, is_new = Part.objects.get_or_create(
                title=title, seller=owner,
                defaults={
                    "category": Category.objects.get(slug=cat), "make": Make.objects.get(slug=make),
                    "vehicle_model": model, "year_from": y1, "year_to": y2, "condition": cond,
                    "price": Decimal(price), "stock": 2, "address": addr, "store": store if in_store else None,
                    "description": f"{title} para {model} {y1}-{y2}. Probada y lista para instalar.",
                },
            )
            created += is_new
            if is_new and i % 4 == 0:
                Offer.objects.create(part=part, discount_percent=15, title="Oferta de la semana",
                                     is_featured=True, created_by=admin,
                                     ends_at=timezone.now() + timedelta(days=30))
            elif is_new and i % 5 == 0:
                Offer.objects.create(part=part, discount_percent=10, title="Liquidación", created_by=seller)

        Banner.objects.get_or_create(
            title="Las piezas que buscas, cerca de ti",
            defaults={"subtitle": "Compra directo a yonkes y tiendas verificadas. Recoge con tu código QR.",
                      "cta_text": "Ver ofertas", "link_url": "/buscar?on_offer=true", "created_by": admin},
        )
        self.stdout.write(self.style.SUCCESS(
            f"Demo lista: {created} piezas nuevas. Usuarios admin / vendedor / comprador con contraseña «{pwd}»."
        ))

    def _user(self, username, email, pwd, role=User.Role.USER, superuser=False):
        user, created = User.objects.get_or_create(username=username, defaults={"email": email, "role": role})
        if created:
            user.set_password(pwd)
            user.is_superuser = superuser
            user.is_verified = superuser
            user.save()
        return user
