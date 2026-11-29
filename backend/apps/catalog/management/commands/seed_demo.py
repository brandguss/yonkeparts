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
from apps.billing.models import Boost, Plan, Subscription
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

        admin_addr, _ = Address.objects.update_or_create(
            user=admin, label="Bodega central",
            defaults={"state": "Chihuahua", "city": "Ciudad Juárez", "neighborhood": "Centro",
                      "street": "Av. 16 de Septiembre 100", "postal_code": "32000",
                      "latitude": Decimal("31.739400"), "longitude": Decimal("-106.486800")},
        )
        seller_addr, _ = Address.objects.update_or_create(
            user=seller, label="Yonke",
            defaults={"state": "Chihuahua", "city": "Ciudad Juárez", "neighborhood": "Salvárcar",
                      "street": "Calle Ejemplo 245", "postal_code": "32599",
                      "latitude": Decimal("31.638500"), "longitude": Decimal("-106.388900")},
        )
        seller_home, _ = Address.objects.update_or_create(
            user=seller, label="Casa",
            defaults={"state": "Chihuahua", "city": "Ciudad Juárez", "neighborhood": "Pradera Dorada",
                      "street": "Calle Ejemplo 12", "postal_code": "32618",
                      "latitude": Decimal("31.681200"), "longitude": Decimal("-106.419700")},
        )
        chih_addr, _ = Address.objects.update_or_create(
            user=seller, label="Sucursal Chihuahua",
            defaults={"state": "Chihuahua", "city": "Chihuahua", "neighborhood": "Industrial",
                      "street": "Av. Tecnológico 3100", "postal_code": "31160",
                      "latitude": Decimal("28.653000"), "longitude": Decimal("-106.084000")},
        )
        seller.whatsapp = seller.whatsapp or "6561234567"
        seller.save(update_fields=["whatsapp"])
        # Sin WhatsApp el comprador no tiene cómo contactar (lo detectó la prueba del navegador)
        official, _ = Store.objects.get_or_create(
            owner=admin, name="YonkeParts Oficial",
            defaults={"description": "Tienda oficial con ofertas y piezas verificadas.",
                      "address": admin_addr, "is_official": True, "is_verified": True,
                      "whatsapp": "6567654321", "phone": "6567654321"},
        )
        seller_store, _ = Store.objects.get_or_create(
            owner=seller, name="Yonke El Güero",
            defaults={"description": "Piezas usadas garantizadas. 20 años desarmando autos en Juárez.",
                      "address": seller_addr, "is_verified": True, "whatsapp": "6561234567",
                      "phone": "6561234567"},
        )
        chih_store, _ = Store.objects.get_or_create(
            owner=seller, name="Yonke El Güero Chihuahua",
            defaults={"description": "Sucursal capital: motores y transmisiones.", "address": chih_addr},
        )

        created = 0
        for i, (title, cat, make, model, y1, y2, cond, price, in_store) in enumerate(PARTS):
            if i % 4 == 0:
                owner, store, addr = admin, official, admin_addr
            elif i % 3 == 0:
                owner, store, addr = seller, chih_store, chih_addr
            else:
                # Las que no van en tienda se publican desde "Casa" (ubicación aproximada en el mapa)
                owner, store, addr = seller, seller_store, (seller_addr if in_store else seller_home)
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

        # El vendedor demo tiene plan Pro y una pieza destacada
        pro = Plan.objects.get(code="pro")
        Subscription.objects.update_or_create(
            user=seller, defaults={"plan": pro, "status": "activa", "current_period_end": timezone.now() + timedelta(days=30)}
        )
        first = Part.objects.filter(seller=seller, status="activa").first()
        if first and not Boost.active().filter(part=first).exists():
            Boost.objects.create(part=first, user=seller, source=Boost.Source.PLAN, ends_at=Boost.default_end())

        # Los usuarios demo ya aceptaron los documentos legales vigentes
        from apps.legal.models import Consent, LegalDocument

        # Modelo de anuncios: la tienda oficial y la del vendedor demo aceptan Pago protegido;
        # la sucursal de Chihuahua solo recibe contacto directo para probar ambos casos.
        Store.objects.filter(pk__in=[official.pk, seller_store.pk]).update(accepts_online_payment=True)

        # Empleado demo en la tienda del vendedor (plan Pro: hasta 3 personas)
        from apps.team.models import StoreMember

        staff = self._user("empleado", "empleado@yonkeparts.mx", pwd)
        StoreMember.objects.get_or_create(
            store=seller_store, user=staff,
            defaults={"title": "Encargado de mostrador", "is_champion": True, "specialty": "Sistema eléctrico",
                      "status": "activo", "joined_at": timezone.now(), "invited_by": seller,
                      "can_manage_orders": True, "can_assign_orders": True, "can_manage_parts": True},
        )

        # Más roles para probar permisos (pruebas/e2e/07-roles.spec.js):
        # - moderador: revisa reportes y calificaciones, no ve ingresos ni cambia roles
        # - ayudante: empleado que solo atiende pedidos (no asigna, no cancela, no edita piezas, no ve finanzas)
        # - particular: vende a su nombre, sin tienda, con plan Gratis
        self._user("moderador", "moderador@yonkeparts.mx", pwd, role=User.Role.MODERATOR)
        helper = self._user("ayudante", "ayudante@yonkeparts.mx", pwd)
        StoreMember.objects.get_or_create(
            store=seller_store, user=helper,
            defaults={"title": "Ayudante de patio", "status": "activo", "joined_at": timezone.now(), "invited_by": seller,
                      "can_manage_orders": True, "can_assign_orders": False, "can_manage_parts": False,
                      "can_view_finances": False, "can_cancel_orders": False},
        )
        private = self._user("particular", "particular@yonkeparts.mx", pwd)
        private_addr, _ = Address.objects.update_or_create(
            user=private, label="Casa",
            defaults={"state": "Chihuahua", "city": "Ciudad Juárez", "neighborhood": "Infonavit Casas Grandes",
                      "street": "Calle Ejemplo 88", "postal_code": "32600",
                      "latitude": Decimal("31.700100"), "longitude": Decimal("-106.430500")},
        )
        private.whatsapp = private.whatsapp or "6569998877"
        private.save(update_fields=["whatsapp"])
        if not Part.objects.filter(seller=private).exists():
            Part.objects.create(
                title="Llanta de refacción 195/65 R15", seller=private, address=private_addr,
                category=Category.objects.get(slug="llantas-y-rines"), make=Make.objects.get(slug="nissan"),
                vehicle_model="Sentra", year_from=2007, year_to=2018, condition="usado", price=Decimal("700"), stock=1,
                description="Casi nueva, la cambié por un juego completo.",
            )

        # Paquete demo en la tienda del vendedor (descuenta la existencia de cada pieza al venderse)
        from apps.catalog.models import Bundle, BundleItem

        store_parts = list(Part.objects.filter(store=seller_store, status="activa", stock__gt=0).order_by("price")[:3])
        if len(store_parts) >= 2 and not Bundle.objects.filter(seller=seller).exists():
            regular = sum(p.price for p in store_parts)
            bundle = Bundle.objects.create(
                seller=seller, store=seller_store, title="Paquete de mantenimiento",
                description="Las piezas que más se cambian juntas, a mejor precio que por separado.",
                price=(regular * Decimal("0.85")).quantize(Decimal("1")),
            )
            BundleItem.objects.bulk_create([BundleItem(bundle=bundle, part=p, quantity=1) for p in store_parts])

        # Inventario al día: una venta por fuera esperando que el comprador la confirme
        # y una pieza a la que ya le preguntamos si sigue disponible
        from apps.orders.models import DirectSale

        buyer_demo = User.objects.get(username="comprador")
        if not DirectSale.objects.filter(seller=seller).exists():
            sold = Part.objects.filter(store=seller_store, status="activa", stock__gte=2).order_by("-price").first()
            if sold:
                from apps.orders.direct import record_direct_sale

                record_direct_sale(seller, part=sold, quantity=1, buyer_login=buyer_demo.username, note="Pagó en efectivo")
        ask = Part.objects.filter(seller=seller, status="activa").order_by("created_at").first()
        if ask and not Part.objects.filter(seller=seller, availability_asked_at__isnull=False).exists():
            Part.objects.filter(pk=ask.pk).update(availability_asked_at=timezone.now())

        # Publicidad demo: un banner y un cuadro aprobados esta semana en Ciudad Juárez
        self._seed_ads(seller, seller_store)
        self._seed_traffic()
        self._seed_wanted(seller)

        # Contactos de ejemplo de los últimos 30 días para ver la página de Estadísticas
        import random

        from apps.leads.models import LeadEvent

        if not LeadEvent.objects.filter(seller=seller, visitor__startswith="demo-").exists():
            rng = random.Random(7)
            parts_demo = list(Part.objects.filter(seller=seller, status="activa"))
            events = []
            for day in range(30):
                for part in parts_demo:
                    views = rng.randint(0, 9)
                    for i in range(views):
                        events.append(LeadEvent(kind="vista", seller=seller, part=part, store=part.store, visitor=f"demo-{day}-{part.pk}-v{i}"))
                    for kind, chance in (("whatsapp", 0.35), ("llamada", 0.12), ("como_llegar", 0.08)):
                        if views and rng.random() < chance:
                            events.append(LeadEvent(kind=kind, seller=seller, part=part, store=part.store, visitor=f"demo-{day}-{part.pk}-{kind}"))
            LeadEvent.objects.bulk_create(events)
            # auto_now_add pone la fecha de hoy: se reparten en los últimos 30 días
            for day in range(30):
                LeadEvent.objects.filter(seller=seller, visitor__startswith=f"demo-{day}-").update(
                    created_at=timezone.now() - timedelta(days=day, hours=2)
                )

        demo_names = ["admin", "vendedor", "comprador", "empleado", "moderador", "ayudante", "particular"]
        for demo_user in User.objects.filter(username__in=demo_names):
            for doc in LegalDocument.objects.filter(is_current=True, kind__in=LegalDocument.REQUIRED_KINDS):
                Consent.objects.get_or_create(user=demo_user, document=doc, defaults={"method": "registro"})

        # Garage, autos en venta y una alerta de búsqueda para probar
        from apps.notifications.models import SavedSearch
        from apps.vehicles.models import Vehicle, VehicleListing

        buyer = User.objects.get(username="comprador")
        nissan, vw, chevy = (Make.objects.get(slug=s) for s in ("nissan", "volkswagen", "chevrolet"))
        Vehicle.objects.get_or_create(owner=buyer, make=nissan, model="Tsuru", year=2010, defaults={"nickname": "El Tsurito", "color": "Blanco"})
        Vehicle.objects.get_or_create(owner=buyer, make=vw, model="Jetta A4", year=2012, defaults={"engine": "2.0L"})
        VehicleListing.objects.get_or_create(
            seller=seller, make=nissan, model="Tsuru", year=2005,
            defaults={"store": seller_store, "address": seller_addr, "condition": "para_piezas", "documents": "solo_desarme",
                      "price": Decimal("18000"), "mileage_km": 310000, "color": "Rojo",
                      "description": "Ideal para desarme: motor completo, transmisión y puertas en buen estado."},
        )
        VehicleListing.objects.get_or_create(
            seller=admin, make=chevy, model="Aveo", year=2014,
            defaults={"store": official, "address": admin_addr, "condition": "funcional", "documents": "factura_original",
                      "price": Decimal("98000"), "mileage_km": 128000, "transmission": "automatica", "negotiable": True,
                      "description": "Un solo dueño, servicios al día."},
        )
        SavedSearch.objects.get_or_create(user=buyer, name="Piezas para mi Jetta", defaults={"params": {"make": "volkswagen", "model": "jetta"}})

        Banner.objects.get_or_create(
            title="Las piezas que buscas, cerca de ti",
            defaults={"subtitle": "Compra directo a yonkes y tiendas verificadas. Recoge con tu código QR.",
                      "cta_text": "Ver ofertas", "link_url": "/buscar?on_offer=true", "created_by": admin},
        )
        self.stdout.write(self.style.SUCCESS(
            f"Demo lista: {created} piezas nuevas. Usuarios admin / moderador / vendedor / empleado / ayudante / particular / comprador con contraseña «{pwd}»."
        ))

    def _user(self, username, email, pwd, role=User.Role.USER, superuser=False):
        user, created = User.objects.get_or_create(username=username, defaults={"email": email, "role": role})
        if created:
            user.set_password(pwd)
            user.is_superuser = superuser
            user.is_verified = superuser
            user.save()
        return user

    def _seed_wanted(self, seller):
        """«Busco esta pieza»: una solicitud con respuesta (para el comprador) y otra por responder (para el vendedor)."""
        from apps.wanted.models import PartRequest, RequestResponse

        buyer = User.objects.get(username="comprador")
        if PartRequest.objects.filter(buyer=buyer).exists():
            return
        nissan, vw = Make.objects.get(slug="nissan"), Make.objects.get(slug="volkswagen")
        answered = PartRequest.objects.create(
            buyer=buyer, title="Faro delantero izquierdo", make=nissan, vehicle_model="Tsuru", year=2012,
            details="El que tiene la base negra. Si viene con foco, mejor.", state="Chihuahua", city="Ciudad Juárez", notified_sellers=3,
        )
        RequestResponse.objects.create(
            request=answered, seller=seller, store=seller.stores.filter(is_active=True).first(), price=Decimal("650"),
            condition="usado", message="Original, sin estrellar. Te lo aparto hoy.",
        )
        PartRequest.objects.create(
            buyer=buyer, title="Marcha", make=vw, vehicle_model="Jetta A4", year=2008,
            details="Motor 2.0, transmisión estándar.", state="Chihuahua", city="Ciudad Juárez", notified_sellers=5,
        )

    def _seed_traffic(self):
        """Visitas de ejemplo al inicio de Juárez (~900 por semana) para ver el avance hacia el siguiente precio."""
        import random

        from apps.ads import pricing
        from apps.ads.models import AdCity, CityVisit

        city = AdCity.objects.filter(city="Ciudad Juárez").first()
        if not city or CityVisit.objects.filter(city=city, visitor__startswith="demo-").exists():
            return
        rng = random.Random(11)
        today = timezone.localdate()
        CityVisit.objects.bulk_create([
            CityVisit(city=city, day=today - timedelta(days=d), visitor=f"demo-{d}-{i}")
            for d in range(1, 29) for i in range(rng.randint(100 + d, 120 + d * 2))
        ])
        pricing.update_city(city, today)

    def _seed_ads(self, seller, store):
        """Imágenes generadas aquí mismo (formas simples) para no depender de archivos externos."""
        from io import BytesIO

        from django.core.files.base import ContentFile
        from PIL import Image, ImageDraw

        from apps.ads.models import AdCampaign, AdCity, AdFormat, AdSlot, monday

        city = AdCity.objects.filter(city="Ciudad Juárez").first()
        if not city or AdCampaign.objects.filter(seller=seller).exists():
            return

        def picture(w, h, accent):
            img = Image.new("RGB", (w, h), (29, 33, 40))
            draw = ImageDraw.Draw(img)
            # Rin estilizado del lado derecho (el texto va a la izquierda)
            cx, cy, r = int(w * 0.75), h // 2, int(h * 0.38)
            draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=accent)
            draw.ellipse((cx - r * 0.72, cy - r * 0.72, cx + r * 0.72, cy + r * 0.72), fill=(29, 33, 40))
            for i in range(5):
                import math

                a = i * 2 * math.pi / 5
                draw.line((cx, cy, cx + math.cos(a) * r * 0.7, cy + math.sin(a) * r * 0.7), fill=accent, width=max(6, h // 30))
            draw.ellipse((cx - r * 0.16, cy - r * 0.16, cx + r * 0.16, cy + r * 0.16), fill=accent)
            buf = BytesIO()
            img.save(buf, "WEBP", quality=85)
            return ContentFile(buf.getvalue(), name="demo-ad.webp")

        week = monday()
        for code, title, subtitle, color in [
            ("banner", "Rines y llantas para todo Juárez", "Juegos completos con montaje incluido esta semana.", (255, 158, 32)),
            ("cuadro", "Afinación completa", "Paquete de mantenimiento a mejor precio.", (33, 94, 97)),
        ]:
            fmt = AdFormat.objects.get(code=code)
            w, h = (1600, 600) if code == "banner" else (800, 800)
            campaign = AdCampaign.objects.create(
                seller=seller, store=store, format=fmt, city=city, title=title, subtitle=subtitle, cta_text="Ver tienda",
                image=picture(w, h, color), target_type="store", target_id=store.id, link_url=f"/tiendas/{store.slug}",
                status=AdCampaign.Status.APPROVED, amount=fmt.price_week, first_week=week, last_week=week,
            )
            AdSlot.objects.create(campaign=campaign, format=fmt, city=city, week_start=week)

