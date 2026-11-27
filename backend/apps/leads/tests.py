"""Modelo de anuncios: contacto directo, Pago protegido opcional, contactos, carga masiva y banners por ciudad."""
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone

from apps.billing.models import Plan, Subscription
from apps.catalog.models import Part
from apps.marketing.models import Banner
from apps.orders.tests import BaseAPITest
from apps.stores.models import Store

from .models import LeadEvent


@override_settings(MEDIA_ROOT="/tmp/yp-test-media")
class AdsModelTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.seller = self.register("yonkero")
        self.buyer = self.register("cliente")
        self.part_id = self._publish(self.seller)
        self.store = Store.objects.get(owner__username="yonkero")

    def test_contact_only_part_cannot_be_bought(self):
        Store.objects.filter(pk=self.store.pk).update(accepts_online_payment=False)
        self.auth(self.buyer)
        detail = self.client.get(f"/api/parts/{self.part_id}/").data
        self.assertFalse(detail["online_payment"])
        res = self.client.post("/api/cart/", {"part": self.part_id}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("WhatsApp", res.data["detail"])

    def test_protected_payment_fee_is_paid_by_buyer(self):
        self.auth(self.buyer)
        cart = self.client.post("/api/cart/", {"part": self.part_id}, format="json").data
        self.assertEqual(Decimal(cart["protected_fee"]), Decimal("50.00"))  # 5% de $1,000
        checkout = self.client.post("/api/checkout/").data
        self.assertEqual(Decimal(checkout["payment"]["amount"]), Decimal("1050.00"))
        self.assertEqual(Decimal(checkout["payment"]["fee_total"]), Decimal("50.00"))

    def test_minimum_fee(self):
        from apps.orders.services import protected_fee

        self.assertEqual(protected_fee(Decimal("100")), Decimal("19.00"))

    def test_leads_are_deduplicated_and_owner_ignored(self):
        self.client.credentials()
        for _ in range(3):
            self.client.post("/api/leads/", {"kind": "whatsapp", "part": self.part_id}, format="json")
        self.client.post("/api/leads/", {"kind": "vista", "part": self.part_id}, format="json")
        self.auth(self.seller)
        self.client.post("/api/leads/", {"kind": "llamada", "part": self.part_id}, format="json")  # el dueño no cuenta
        self.assertEqual(LeadEvent.objects.filter(kind="whatsapp").count(), 1)
        self.assertEqual(LeadEvent.objects.filter(kind="llamada").count(), 0)
        stats = self.client.get("/api/leads/stats/").data
        self.assertEqual(stats["contacts"], 1)
        self.assertEqual(stats["contact_rate"], 100.0)
        self.assertFalse(stats["full"])  # Plan Gratis: solo totales
        self.assertNotIn("daily", stats)

    def test_bulk_import_requires_plan_and_validates_rows(self):
        self.auth(self.seller)
        csv = (
            "titulo,categoria,precio,existencia,condicion,marca,modelo,anio_desde,anio_hasta\n"
            "Alternador Nissan Tsuru,Sistema eléctrico,1200,1,usado,Nissan,Tsuru,2001,2017\n"
            "Faro,Sistema eléctrico,300,1,usado,,,,\n"  # título muy corto
            "Marcha Jetta A4,No existe,900,1,usado,,,,\n"
        ).encode()
        upload = lambda: SimpleUploadedFile("piezas.csv", csv, content_type="text/csv")  # noqa: E731
        res = self.client.post("/api/parts/import/", {"file": upload(), "store": self.store.id}, format="multipart")
        self.assertEqual(res.status_code, 402)
        Subscription.objects.create(user_id=self.store.owner_id, plan=Plan.objects.get(code="pro"), status="activa",
                                    current_period_end=timezone.now() + timezone.timedelta(days=30))
        preview = self.client.post("/api/parts/import/", {"file": upload(), "store": self.store.id, "preview": "1"}, format="multipart").data
        self.assertEqual((preview["valid"], len(preview["errors"])), (1, 2))
        self.assertFalse(Part.objects.filter(title="Alternador Nissan Tsuru").exists())
        res = self.client.post("/api/parts/import/", {"file": upload(), "store": self.store.id}, format="multipart")
        self.assertEqual(res.data["created"], 1, res.data)
        part = Part.objects.get(title="Alternador Nissan Tsuru")
        self.assertEqual((part.store_id, part.year_from, part.make.name), (self.store.id, 2001, "Nissan"))
        self.assertEqual(res.data["errors"][1]["row"], 4)
        self.assertEqual(self.client.get("/api/parts/import/").status_code, 200)

    def test_city_banners_and_counters(self):
        national = Banner.objects.create(title="Nacional")
        local = Banner.objects.create(title="Juárez", city="Ciudad Juárez", state="Chihuahua")
        Banner.objects.create(title="Monterrey", city="Monterrey", state="Nuevo León")
        titles = [b["title"] for b in self.client.get("/api/home/?state=Chihuahua&city=Ciudad Juárez").data["banners"]]
        self.assertEqual(titles[:2], ["Juárez", "Nacional"])
        self.assertNotIn("Monterrey", titles)
        self.assertEqual([b["title"] for b in self.client.get("/api/home/").data["banners"]], ["Nacional"])
        self.client.post(f"/api/banners/{local.id}/click/")
        local.refresh_from_db()
        national.refresh_from_db()
        self.assertEqual((local.impressions, local.clicks, national.impressions), (1, 1, 2))
