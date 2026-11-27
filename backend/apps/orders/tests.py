"""Pruebas del flujo completo: registro → publicar → carrito → pago → QR → entrega."""
from decimal import Decimal
from io import BytesIO

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import override_settings
from PIL import Image
from rest_framework.test import APITestCase

from apps.accounts.models import Address, User
from apps.catalog.models import Category, Part
from apps.marketing.models import Offer


def fake_image():
    buffer = BytesIO()
    Image.new("RGB", (40, 40), "orange").save(buffer, "JPEG")
    return SimpleUploadedFile("pieza.jpg", buffer.getvalue(), content_type="image/jpeg")


@override_settings(MEDIA_ROOT="/tmp/yp-test-media")
class BaseAPITest(APITestCase):
    """Utilidades comunes: registrar usuarios, autenticar y publicar."""

    def setUp(self):
        cache.clear()  # Reinicia los límites de peticiones entre pruebas
        call_command("seed_catalog", verbosity=0)

    def register(self, username):
        res = self.client.post("/api/auth/register/", {
            "username": username, "email": f"{username}@test.mx",
            "password": "Pieza$egura2026", "password2": "Pieza$egura2026", "accept_terms": True,
        }, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        return res.data["tokens"]["access"]

    def auth(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def _publish(self, seller_token):
        self.auth(seller_token)
        addr = self.client.post("/api/auth/addresses/", {
            "label": "Yonke", "state": "Chihuahua", "city": "Ciudad Juárez", "postal_code": "32599",
        }, format="json")
        self.assertEqual(addr.status_code, 201, addr.data)
        store = self.client.post("/api/stores/", {"name": "Mi Yonke", "address": addr.data["id"], "accepts_online_payment": True}, format="json")
        self.assertEqual(store.status_code, 201, store.data)
        res = self.client.post("/api/parts/", {
            "title": "Alternador Tsuru", "category": Category.objects.get(slug="sistema-electrico").id,
            "price": "1000.00", "stock": 1, "condition": "usado", "store": store.data["id"],
            "year_from": 1995, "year_to": 2017, "uploaded_images": [fake_image()],
        }, format="multipart")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["location_city"], "Ciudad Juárez")  # Tomó la dirección de la tienda
        self.assertEqual(len(res.data["images"]), 1)
        return res.data["id"]


@override_settings(MEDIA_ROOT="/tmp/yp-test-media")
class FullFlowTests(BaseAPITest):
    def test_register_rules(self):
        self.register("juan")
        # Usuario repetido (sin importar mayúsculas)
        res = self.client.post("/api/auth/register/", {
            "username": "JUAN", "email": "otro@test.mx", "password": "Pieza$egura2026", "password2": "Pieza$egura2026", "accept_terms": True,
        }, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("username", res.data)
        # Contraseña débil
        res = self.client.post("/api/auth/register/", {
            "username": "pedro", "email": "p@test.mx", "password": "12345678", "password2": "12345678", "accept_terms": True,
        }, format="json")
        self.assertIn("password", res.data)
        # Login con correo
        res = self.client.post("/api/auth/login/", {"login": "JUAN@test.mx", "password": "Pieza$egura2026"}, format="json")
        self.assertEqual(res.status_code, 200)
        res = self.client.post("/api/auth/login/", {"login": "juan", "password": "mala"}, format="json")
        self.assertEqual(res.status_code, 401)

    def test_google_not_configured(self):
        res = self.client.post("/api/auth/google/", {"credential": "x"}, format="json")
        self.assertEqual(res.status_code, 501)

    def test_full_purchase_flow(self):
        seller = self.register("vendedor")
        buyer = self.register("comprador")
        part_id = self._publish(seller)
        Offer.objects.create(part_id=part_id, discount_percent=10)

        # Búsqueda con filtros
        self.client.credentials()
        res = self.client.get("/api/parts/", {"q": "alternador", "year": 2005, "state": "Chihuahua"})
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(Decimal(res.data["results"][0]["final_price"]), Decimal("900.00"))

        # Carrito y checkout
        self.auth(buyer)
        self.assertEqual(self.client.post("/api/cart/", {"part": part_id}, format="json").status_code, 201)
        checkout = self.client.post("/api/checkout/")
        self.assertEqual(checkout.status_code, 201, checkout.data)
        checkout_id = checkout.data["payment"]["checkout_id"]
        code = checkout.data["orders"][0]["code"]

        # Pago rechazado: no se descuenta stock
        res = self.client.post(f"/api/checkout/{checkout_id}/pay/", {"token": "tok_declined"}, format="json")
        self.assertEqual(res.status_code, 402)
        self.assertEqual(Part.objects.get(pk=part_id).stock, 1)

        # Pago aprobado
        res = self.client.post(f"/api/checkout/{checkout_id}/pay/", {
            "token": "tok_approved", "card_brand": "visa", "card_last4": "4242",
        }, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        part = Part.objects.get(pk=part_id)
        self.assertEqual((part.stock, part.status), (0, "vendida"))
        order = self.client.get(f"/api/orders/{code}/").data
        self.assertEqual(order["status"], "pagado")
        self.assertIsNone(order["qr"])  # Todavía no hay QR

        # Vendedor alista y marca lista
        self.auth(seller)
        self.assertEqual(self.client.post(f"/api/orders/{code}/advance/").data["status"], "alistando")
        self.assertEqual(self.client.post(f"/api/orders/{code}/advance/").data["status"], "lista")

        # Comprador ya ve su QR
        self.auth(buyer)
        qr = self.client.get(f"/api/orders/{code}/").data["qr"]
        self.assertTrue(qr["image"].startswith("data:image/png;base64,"))
        token = qr["url"].split("t=")[1]

        # El comprador no puede confirmar su propia entrega; el vendedor sí, solo con token válido
        self.assertEqual(self.client.post(f"/api/orders/{code}/confirm-pickup/", {"token": token}).status_code, 400)
        self.auth(seller)
        self.assertEqual(self.client.post(f"/api/orders/{code}/confirm-pickup/", {"token": "malo"}).status_code, 400)
        res = self.client.post(f"/api/orders/{code}/confirm-pickup/", {"token": token})
        self.assertEqual(res.data["status"], "entregada")

        # Calificación con compra verificada
        self.auth(buyer)
        res = self.client.post("/api/reviews/", {"part": part_id, "rating": 5, "comment": "Excelente"}, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(res.data["verified_purchase"])

    def test_admin_roles_and_reports(self):
        admin = User.objects.create_user("jefe", "jefe@test.mx", "x", role="admin")
        self.assertTrue(admin.is_staff)
        user_token = self.register("usuario")
        part_owner = self.register("dueno")
        part_id = self._publish(part_owner)

        self.auth(user_token)
        self.assertEqual(self.client.get("/api/panel/users/").status_code, 403)
        rep = self.client.post("/api/reports/", {"target_type": "part", "part": part_id, "reason": "fraude"}, format="json")
        self.assertEqual(rep.status_code, 201, rep.data)

        self.client.force_authenticate(admin)
        res = self.client.post(f"/api/panel/reports/{rep.data['id']}/resolve/", {
            "status": "resuelto", "action": "pause_part", "note": "Revisado",
        }, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(Part.objects.get(pk=part_id).status, "pausada")
        target = User.objects.get(username="usuario")
        res = self.client.patch(f"/api/panel/users/{target.id}/", {"role": "moderator", "is_verified": True}, format="json")
        self.assertEqual(res.data["role"], "moderator")
        self.assertEqual(self.client.get("/api/panel/stats/").status_code, 200)
        self.assertEqual(self.client.get("/api/home/").status_code, 200)


@override_settings(MEDIA_ROOT="/tmp/yp-test-media")
class MonetizationAndExtrasTests(BaseAPITest):
    """Código de entrega, comisión, límites del plan, destacados, favoritos y mapa."""

    def _buy_ready_order(self):
        seller = self.register("taller")
        buyer = self.register("cliente")
        part_id = self._publish(seller)
        self.auth(buyer)
        self.client.post("/api/cart/", {"part": part_id}, format="json")
        checkout = self.client.post("/api/checkout/").data
        self.client.post(f"/api/checkout/{checkout['payment']['checkout_id']}/pay/", {"token": "tok_approved"}, format="json")
        code = checkout["orders"][0]["code"]
        self.auth(seller)
        self.client.post(f"/api/orders/{code}/advance/")
        self.client.post(f"/api/orders/{code}/advance/")
        return seller, buyer, code, part_id

    def test_pickup_code_and_no_commission(self):
        seller, buyer, code, _ = self._buy_ready_order()
        self.auth(buyer)
        data = self.client.get(f"/api/orders/{code}/").data
        pickup_code = data["qr"]["code"]
        self.assertRegex(pickup_code, r"^\d{6}$")
        self.assertIsNone(data["commission"])  # El comprador no ve la comisión
        self.auth(seller)
        detail = self.client.get(f"/api/orders/{code}/").data
        # Modelo de anuncios: sin comisión; el vendedor recibe el precio completo
        self.assertEqual(Decimal(detail["commission"]["amount"]), Decimal("0.00"))
        self.assertEqual(Decimal(detail["commission"]["payout"]), Decimal("1000.00"))
        wrong = "000000" if pickup_code != "000000" else "111111"
        res = self.client.post("/api/orders/pickup-by-code/", {"pickup_code": wrong}, format="json")
        self.assertEqual(res.status_code, 400)
        res = self.client.post("/api/orders/pickup-by-code/", {"pickup_code": pickup_code}, format="json")
        self.assertEqual(res.data["status"], "entregada", res.data)

    def test_plan_limits_subscription_and_boost(self):
        seller = self.register("limitado")
        part_id = self._publish(seller)
        self.assertEqual(self.client.get("/api/billing/me/").data["plan"]["code"], "gratis")
        # Gratis: 1 tienda → la segunda se rechaza
        self.assertEqual(self.client.post("/api/stores/", {"name": "Otra tienda"}, format="json").status_code, 400)
        # Sin créditos y sin pago no se puede destacar
        self.assertEqual(self.client.post("/api/billing/boosts/", {"part": part_id}, format="json").status_code, 402)
        res = self.client.post("/api/billing/boosts/", {"part": part_id, "token": "tok_approved"}, format="json")
        self.assertEqual(res.data["source"], "pagado")
        # Suscripción Pro rechazada y luego aprobada
        self.assertEqual(self.client.post("/api/billing/subscribe/", {"plan": "pro", "token": "tok_declined"}, format="json").status_code, 402)
        self.assertEqual(self.client.post("/api/billing/subscribe/", {"plan": "pro", "token": "tok_approved"}, format="json").status_code, 200)
        me = self.client.get("/api/billing/me/").data
        self.assertEqual((me["plan"]["code"], me["usage"]["boosts_left"]), ("pro", 5))
        res = self.client.post("/api/billing/boosts/", {"part": part_id}, format="json")
        self.assertEqual(res.data["source"], "plan")
        self.assertEqual(self.client.post("/api/stores/", {"name": "Segunda tienda"}, format="json").status_code, 201)
        # La pieza destacada sale primero y con insignia Pro
        first = self.client.get("/api/parts/").data["results"][0]
        self.assertTrue(first["is_boosted"])
        self.assertEqual(first["seller_badge"], "Pro")

    def test_favorites_profile_and_map(self):
        seller = self.register("favorito")
        part_id = self._publish(seller)
        Address.objects.filter(user__username="favorito").update(latitude=31.7, longitude=-106.4)
        buyer = self.register("fan")
        self.auth(buyer)
        store_slug = self.client.get(f"/api/parts/{part_id}/").data["store"]["slug"]
        self.assertTrue(self.client.post("/api/favorites/toggle/", {"store": store_slug}, format="json").data["is_favorite"])
        self.assertTrue(self.client.post("/api/favorites/toggle/", {"seller": "favorito"}, format="json").data["is_favorite"])
        favs = self.client.get("/api/favorites/").data
        self.assertEqual((len(favs["stores"]), len(favs["sellers"])), (1, 1))
        profile = self.client.get("/api/sellers/favorito/").data
        self.assertTrue(profile["is_favorite"])
        self.assertIn("distribution", profile["rating"])
        stores = self.client.get("/api/stores/", {"has_location": "true"}).data["results"]
        self.assertEqual(stores[0]["map_point"], {"lat": 31.7, "lng": -106.4, "approx": False})
        part = self.client.get("/api/parts/", {"has_location": "true"}).data["results"][0]
        self.assertFalse(part["map_point"]["approx"])  # Pieza de tienda: ubicación exacta de la tienda
        # Quitar de favoritos
        self.assertFalse(self.client.post("/api/favorites/toggle/", {"store": store_slug}, format="json").data["is_favorite"])
