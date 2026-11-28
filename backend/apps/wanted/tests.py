"""«Busco esta pieza»: pedir, avisar a vendedores de la zona, responder con límite del plan Gratis, elegir y vencer."""
from datetime import timedelta

from django.test import override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Make, Part
from apps.notifications.models import Notification
from apps.orders.tests import BaseAPITest

from . import services
from .models import PartRequest


@override_settings(MEDIA_ROOT="/tmp/yp-test-media")
class WantedTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.seller_token = self.register("yonkenissan")
        part_id = self._publish(self.seller_token)
        self.seller = User.objects.get(username="yonkenissan")
        self.nissan = Make.objects.get(slug="nissan")
        Part.objects.filter(pk=part_id).update(make=self.nissan)
        self.buyer_token = self.register("necesito")
        self.auth(self.buyer_token)

    def _ask(self, **extra):
        data = {"title": "Faro izquierdo", "make": self.nissan.id, "vehicle_model": "Tsuru", "year": 2010,
                "state": "Chihuahua", "city": "Ciudad Juárez", **extra}
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post("/api/wanted/", data, format="json")

    def test_full_flow(self):
        res = self._ask()
        self.assertEqual(res.status_code, 201, res.data)
        req_id = res.data["id"]
        # Se avisó al yonke que maneja Nissan en el mismo estado
        self.assertTrue(Notification.objects.filter(user=self.seller, title__startswith="Buscan: Faro izquierdo").exists())
        self.assertEqual(PartRequest.objects.get(pk=req_id).notified_sellers, 1)

        # El vendedor la ve en su bandeja y responde (una sola vez)
        self.auth(self.seller_token)
        inbox = self.client.get("/api/wanted/inbox/").data
        self.assertEqual([r["id"] for r in inbox["results"]], [req_id])
        self.assertEqual(inbox["results"][0]["buyer_name"], "necesito")
        self.assertNotIn("buyer", inbox["results"][0])  # Sin datos de contacto del comprador
        res = self.client.post(f"/api/wanted/{req_id}/respond/", {"price": "850", "condition": "usado", "message": "Original"}, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(self.client.post(f"/api/wanted/{req_id}/respond/", {"price": "800"}, format="json").status_code, 400)

        # El comprador ve la respuesta con WhatsApp y la elige
        self.auth(self.buyer_token)
        detail = self.client.get(f"/api/wanted/{req_id}/").data
        response = detail["responses"][0]
        self.assertEqual((response["price"], response["seller_name"]), ("850.00", "Mi Yonke"))
        res = self.client.post(f"/api/wanted/{req_id}/choose/", {"response": response["id"]}, format="json")
        self.assertEqual(res.data["status"], "conseguida")
        self.assertTrue(Notification.objects.filter(user=self.seller, title__startswith="Te eligieron").exists())

    def test_limits_and_expiry(self):
        for i in range(services.MAX_OPEN):
            self.assertEqual(self._ask(title=f"Pieza número {i}").status_code, 201)
        self.assertEqual(self._ask().status_code, 400)  # Máximo de solicitudes abiertas
        # Plan Gratis: respuestas limitadas al mes
        self.auth(self.seller_token)
        with override_settings(YP={**__import__("django.conf").conf.settings.YP, "WANTED_FREE_RESPONSES": 1}):
            ids = list(PartRequest.objects.values_list("id", flat=True))
            self.assertEqual(self.client.post(f"/api/wanted/{ids[0]}/respond/", {"price": "100"}, format="json").status_code, 201)
            res = self.client.post(f"/api/wanted/{ids[1]}/respond/", {"price": "100"}, format="json")
            self.assertEqual(res.status_code, 400)
            self.assertIn("Pro", res.data["detail"])
        # A los 15 días vencen y ya no aparecen
        self.assertEqual(services.expire_old(timezone.now() + timedelta(days=16)), services.MAX_OPEN)
        self.assertEqual(self.client.get("/api/wanted/inbox/").data["results"], [])


class SiteSwitchTests(BaseAPITest):
    """Interruptor del Pago protegido, configuración pública y SEO."""

    @override_settings(MEDIA_ROOT="/tmp/yp-test-media")
    def test_protected_payment_switch(self):
        from django.conf import settings

        part_id = self._publish(self.register("vende"))
        self.client.credentials()
        self.assertTrue(self.client.get(f"/api/parts/{part_id}/").data["online_payment"])
        with override_settings(YP={**settings.YP, "PROTECTED_PAYMENT_ENABLED": False}):
            self.assertFalse(self.client.get("/api/config/").json()["protected_payment"])
            self.assertFalse(self.client.get(f"/api/parts/{part_id}/").data["online_payment"])
            self.auth(self.register("compra"))
            self.assertEqual(self.client.post("/api/cart/", {"part": part_id}, format="json").status_code, 400)

    @override_settings(MEDIA_ROOT="/tmp/yp-test-media")
    def test_share_preview_and_sitemap(self):
        part_id = self._publish(self.register("comparte"))
        self.client.credentials()
        html = self.client.get(f"/seo/partes/{part_id}").content.decode()
        self.assertIn('property="og:title" content="Alternador Tsuru"', html)
        self.assertIn('property="og:image"', html)
        self.assertIn(f"/partes/{part_id}</loc>", self.client.get("/sitemap.xml").content.decode())
        self.assertIn("Disallow: /panel", self.client.get("/robots.txt").content.decode())
        self.assertEqual(self.client.get("/seo/partes/999999").status_code, 404)
