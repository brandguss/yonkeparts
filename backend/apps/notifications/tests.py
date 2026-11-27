"""Notificaciones (app y correo), alertas, garage y clasificados de autos."""
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings

from apps.accounts.models import Address
from apps.catalog.models import Make, Part
from apps.notifications.models import Notification, NotificationPreference
from apps.orders.tests import BaseAPITest


@override_settings(MEDIA_ROOT="/tmp/yp-test-media", EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class NotificationTests(BaseAPITest):
    def _buy(self, seller, buyer, part_id):
        self.auth(buyer)
        self.client.post("/api/cart/", {"part": part_id}, format="json")
        checkout = self.client.post("/api/checkout/").data
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(f"/api/checkout/{checkout['payment']['checkout_id']}/pay/", {"token": "tok_approved", "card_brand": "visa", "card_last4": "4242"}, format="json")
        return checkout["orders"][0]["code"]

    def test_purchase_flow_notifications_and_emails(self):
        seller = self.register("vende")
        buyer = self.register("compra")
        part_id = self._publish(seller)
        code = self._buy(seller, buyer, part_id)
        subjects = [m.subject for m in mail.outbox]
        self.assertTrue(any("compra está confirmada" in s for s in subjects), subjects)
        self.assertTrue(any("Nueva venta" in s for s in subjects), subjects)

        # Vendedor apaga correos de ventas: ya no le llegan, pero la notificación en la app sí
        NotificationPreference.objects.filter(user__username="vende").update(email_sales=False)
        self.auth(seller)
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(f"/api/orders/{code}/advance/")
            self.client.post(f"/api/orders/{code}/advance/")
        ready = [m for m in mail.outbox if "lista para recoger" in m.subject]
        self.assertEqual(len(ready), 1)
        html = ready[0].alternatives[0][0]
        self.assertIn("cid:qr", html)  # QR incrustado
        self.assertTrue(any(a.get_content_type() == "image/png" for a in ready[0].attachments))

        self.auth(buyer)
        summary = self.client.get("/api/notifications/summary/").data
        self.assertGreaterEqual(summary["unread_count"], 3)
        self.client.post("/api/notifications/read/", {}, format="json")
        self.assertEqual(self.client.get("/api/notifications/summary/").data["unread_count"], 0)
        self.assertTrue(Notification.objects.filter(user__username="vende", kind="venta").exists())

    def test_saved_search_alert(self):
        buyer = self.register("busca")
        self.auth(buyer)
        res = self.client.post("/api/alerts/", {"name": "Alternadores", "params": {"q": "alternador", "page": "2"}}, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["params"], {"q": "alternador"})  # Se descartan filtros no permitidos
        self.assertEqual(self.client.post("/api/alerts/", {"name": "Vacía", "params": {}}, format="json").status_code, 400)
        seller = self.register("publica")
        with self.captureOnCommitCallbacks(execute=True):
            self._publish(seller)  # Publica «Alternador Tsuru»
        self.assertTrue(Notification.objects.filter(user__username="busca", kind="alerta").exists())
        self.assertTrue(any("Encontramos" in m.subject for m in mail.outbox))

    def test_monthly_report_command(self):
        seller = self.register("mensual")
        buyer = self.register("cliente2")
        part_id = self._publish(seller)
        self._buy(seller, buyer, part_id)
        from django.utils import timezone

        month = timezone.localdate().strftime("%Y-%m")
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            call_command("send_monthly_reports", month=month, verbosity=0)
        self.assertEqual(len([m for m in mail.outbox if "resumen" in m.subject]), 2)


@override_settings(MEDIA_ROOT="/tmp/yp-test-media")
class GarageAndVehicleTests(BaseAPITest):
    def test_garage_and_fit(self):
        seller = self.register("garage1")
        part_id = self._publish(seller)
        Part.objects.filter(pk=part_id).update(make=Make.objects.get(slug="nissan"), vehicle_model="Tsuru")
        buyer = self.register("garage2")
        self.auth(buyer)
        nissan = Make.objects.get(slug="nissan").id
        first = self.client.post("/api/garage/", {"make": nissan, "model": "Tsuru III", "year": 2010}, format="json")
        self.assertEqual(first.status_code, 201, first.data)
        self.assertTrue(first.data["is_primary"])
        second = self.client.post("/api/garage/", {"make": nissan, "model": "Sentra", "year": 2020, "vin": "bad"}, format="json")
        self.assertEqual(second.status_code, 400)
        detail = self.client.get(f"/api/parts/{part_id}/").data
        self.assertEqual(len(detail["fits_my_vehicles"]), 1)  # Tsuru 2010 dentro de 1995–2017
        self.assertEqual(first.data["search_params"], {"make": "nissan", "model": "Tsuru III", "year": 2010})

    def test_vehicle_listing_rules(self):
        seller = self.register("autos1")
        self.auth(seller)
        addr = self.client.post("/api/auth/addresses/", {"label": "Patio", "state": "Chihuahua", "city": "Ciudad Juárez"}, format="json").data
        base = {"make": Make.objects.get(slug="ford").id, "model": "Focus", "year": 2012, "price": "45000", "address": addr["id"]}
        bad = self.client.post("/api/vehicles/", {**base, "documents": "solo_desarme", "condition": "funcional"}, format="json")
        self.assertIn("documents", bad.data)
        ok = self.client.post("/api/vehicles/", {**base, "condition": "para_piezas", "documents": "solo_desarme"}, format="json")
        self.assertEqual(ok.status_code, 201, ok.data)
        # Plan Gratis: 1 auto activo a la vez
        self.assertEqual(self.client.post("/api/vehicles/", base, format="json").status_code, 400)
        self.client.credentials()
        listing = self.client.get("/api/vehicles/", {"condition": "para_piezas"}).data["results"][0]
        self.assertEqual(listing["title"], "Ford Focus 2012")
        self.assertTrue(listing["map_point"] is None or listing["map_point"]["approx"])
        rep_user = self.register("reporta")
        self.auth(rep_user)
        res = self.client.post("/api/reports/", {"target_type": "vehicle", "vehicle": listing["id"], "reason": "fraude"}, format="json")
        self.assertEqual(res.status_code, 201, res.data)
