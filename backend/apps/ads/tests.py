"""Publicidad de vendedores: calendario con lugares limitados, precio, pago, revisión, reembolso y muestra en el inicio."""
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from PIL import Image

from apps.accounts.models import Address, User
from apps.billing.models import Charge, Plan, Subscription
from apps.orders.tests import BaseAPITest
from apps.stores.models import Store

from . import services
from . import pricing
from .models import AdCampaign, AdCity, AdFormat, CityVisit, PriceTier, monday


def banner_image(w=1600, h=600, name="banner.jpg"):
    buf = BytesIO()
    Image.new("RGB", (w, h), (255, 158, 32)).save(buf, "JPEG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


@override_settings(MEDIA_ROOT="/tmp/yp-test-media")
class AdsTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        from django.core.cache import cache

        cache.clear()  # Las vistas se deduplican en caché
        self.seller = self.register("anunciante")
        self._publish(self.seller)
        self.store = Store.objects.get(owner__username="anunciante")
        self.city = AdCity.objects.get(city="Ciudad Juárez")
        self.next_week = (monday() + timedelta(days=7)).isoformat()

    def _buy(self, weeks=None, fmt="banner", image=None, token="tok_approved"):
        return self.client.post("/api/ads/campaigns/", {
            "format": fmt, "city": self.city.id, "weeks": ",".join(weeks or [self.next_week]), "title": "Todo para Tsuru",
            "subtitle": "20% en suspensión", "cta_text": "Ver tienda", "target_type": "store", "target_id": self.store.id,
            "image": image or banner_image(), "token": token, "card_last4": "4242", "accept_guidelines": "true",
        }, format="multipart")

    def test_quote_discounts(self):
        fmt = AdFormat.objects.get(code="banner")
        weeks = [monday() + timedelta(days=7 * i) for i in range(1, 5)]
        q = services.quote(self.store.owner, fmt, weeks)  # sin ciudad: precio normal
        self.assertEqual((q["free_weeks"], Decimal(q["total"])), (1, Decimal("1047.00")))  # 4 semanas, paga 3
        q = services.quote(self.store.owner, fmt, weeks, self.city)  # ciudad nueva: precio de lanzamiento
        self.assertEqual((q["tier"], Decimal(q["total"])), ("lanzamiento", Decimal("447.00")))
        Subscription.objects.create(user=self.store.owner, plan=Plan.objects.get(code="yonke"), status="activa",
                                    current_period_end=timezone.now() + timedelta(days=30))
        q = services.quote(self.store.owner, AdFormat.objects.get(code="cuadro"), weeks[:1])
        self.assertEqual(Decimal(q["total"]), Decimal("0.00"))  # Yonke: 1 semana de cuadro incluida

    def test_buy_review_and_show_in_home(self):
        self.auth(self.seller)
        self.assertEqual(self._buy(image=banner_image(800, 300)).status_code, 400)  # imagen chica
        res = self._buy()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["status"], "en_revision")
        self.assertTrue(Charge.objects.filter(kind="anuncio", amount=Decimal("149")).exists())  # lanzamiento
        # El admin lo aprueba y en esa semana sale en el carrusel de la ciudad
        admin = self.register("jefa")
        User.objects.filter(username="jefa").update(role="admin")
        self.auth(admin)
        self.assertEqual(self.client.post(f"/api/panel/ads/{res.data['id']}/review/", {"approve": True}, format="json").status_code, 200)
        AdCampaign.objects.filter(pk=res.data["id"]).update(first_week=monday())
        AdCampaign.objects.get(pk=res.data["id"]).slots.update(week_start=monday())
        home = self.client.get("/api/home/?state=Chihuahua&city=Ciudad Juárez").data
        self.assertEqual(home["banners"][0]["title"], "Todo para Tsuru")
        self.assertEqual(home["banners"][0]["advertiser"], self.store.name)
        self.assertFalse(any(b.get("ad_id") for b in self.client.get("/api/home/?state=Nuevo León&city=Monterrey").data["banners"]))
        # La vista se cuenta cuando el navegador avisa que el banner apareció en pantalla
        self.assertEqual(AdCampaign.objects.get(pk=res.data["id"]).impressions, 0)
        self.client.post("/api/ads/impressions/", {"ads": [res.data["id"]]}, format="json")
        self.client.post("/api/ads/impressions/", {"ads": [res.data["id"]]}, format="json")
        self.assertEqual(AdCampaign.objects.get(pk=res.data["id"]).impressions, 1)

    def test_slots_are_limited(self):
        fmt = AdFormat.objects.get(code="banner")
        fmt.slots_per_city = 1
        fmt.save()
        self.auth(self.seller)
        self.assertEqual(self._buy().status_code, 201)
        other = self.register("otroyonke")
        self._publish(other)
        store = Store.objects.get(owner__username="otroyonke")
        self.auth(other)
        res = self.client.post("/api/ads/campaigns/", {
            "format": "banner", "city": self.city.id, "weeks": self.next_week, "title": "Otro anuncio", "target_type": "store",
            "target_id": store.id, "image": banner_image(), "token": "tok_approved", "accept_guidelines": "true",
        }, format="multipart")
        self.assertEqual(res.status_code, 400)
        self.assertIn("llenar", res.data["detail"])
        avail = self.client.get(f"/api/ads/availability/?ad_format=banner&city={self.city.id}")
        self.assertFalse(avail.data[0]["available"], avail.data)

    def test_reject_fix_and_refund_if_not_fixed(self):
        self.auth(self.seller)
        res = self._buy()
        campaign = AdCampaign.objects.get(pk=res.data["id"])
        admin = self.register("revisor")
        User.objects.filter(username="revisor").update(role="admin")
        self.auth(admin)
        self.assertEqual(self.client.post(f"/api/panel/ads/{campaign.id}/review/", {"approve": False}, format="json").status_code, 400)
        self.client.post(f"/api/panel/ads/{campaign.id}/review/", {"approve": False, "reason": "La imagen tiene un teléfono."}, format="json")
        # El vendedor corrige y vuelve a revisión
        self.auth(self.seller)
        res = self.client.patch(f"/api/ads/campaigns/{campaign.id}/", {"title": "Todo para Tsuru 2"}, format="multipart")
        self.assertEqual(res.data["status"], "en_revision")
        # Si llega su semana sin aprobarse, se reembolsa completo
        refunded, _ = services.run_daily(today=campaign.first_week)
        campaign.refresh_from_db()
        self.assertEqual((refunded, campaign.status), (1, "cancelado"))
        self.assertTrue(Charge.objects.filter(kind="anuncio", amount=Decimal("-149")).exists())

    def test_target_must_be_own(self):
        other = self.register("ajeno")
        self.auth(other)
        Address.objects.create(user=User.objects.get(username="ajeno"), label="x", street="x", city="Ciudad Juárez", state="Chihuahua", postal_code="32000")
        res = self._buy()
        self.assertEqual(res.status_code, 400)


class TrafficPricingTests(BaseAPITest):
    """El precio de la publicidad sube con el tráfico de la ciudad, con aviso, y baja si el tráfico cae."""

    def setUp(self):
        super().setUp()
        from django.core.cache import cache

        cache.clear()
        self.city = AdCity.objects.get(city="Ciudad Juárez")
        self.today = timezone.localdate()

    def _traffic(self, per_day, days=28):
        CityVisit.objects.filter(city=self.city).delete()
        CityVisit.objects.bulk_create([
            CityVisit(city=self.city, day=self.today - timedelta(days=d), visitor=f"v{d}-{i}")
            for d in range(1, days + 1) for i in range(per_day)
        ])

    def test_home_counts_one_visit_per_person_per_day(self):
        ua = {"HTTP_USER_AGENT": "Mozilla/5.0 (Windows NT 10.0)"}
        for _ in range(3):
            self.client.get("/api/home/?state=Chihuahua&city=Ciudad Juárez", **ua)
        self.client.get("/api/home/?state=Chihuahua&city=Ciudad Juárez", HTTP_USER_AGENT="Googlebot/2.1")
        self.assertEqual(CityVisit.objects.filter(city=self.city).count(), 1)
        home = self.client.get("/api/home/?state=Chihuahua&city=Ciudad Juárez", **ua).data
        self.assertEqual(home["ad_prices"], {"banner": "149.00", "cuadro": "59.00"})

    def test_rises_with_notice_and_keeps_bought_price(self):
        self._traffic(per_day=300)  # 2,100 por semana: alcanza crecimiento
        self.assertEqual(pricing.update_city(self.city, self.today), "pending")
        self.city.refresh_from_db()
        self.assertEqual((self.city.price_tier, self.city.pending_tier), ("lanzamiento", "crecimiento"))
        self.assertEqual(self.city.pending_from, self.today + timedelta(days=7))
        # Durante el aviso se sigue cobrando el precio actual
        fmt = AdFormat.objects.get(code="banner")
        self.assertEqual(services.quote(self.register("yonkero"), fmt, [monday() + timedelta(days=7)], self.city)["price_week"], "149.00")
        # Pasados los 7 días, aplica el nuevo nivel
        self.assertEqual(pricing.update_city(self.city, self.today + timedelta(days=7)), "up")
        self.city.refresh_from_db()
        self.assertEqual(self.city.price_tier, "crecimiento")
        self.assertEqual(pricing.city_pricing(self.city)["prices"]["banner"], "249.00")

    def test_needs_two_weeks_of_data_to_rise(self):
        self._traffic(per_day=2000, days=5)
        self.assertEqual(pricing.update_city(self.city, self.today), "")
        self.city.refresh_from_db()
        self.assertEqual(self.city.price_tier, "lanzamiento")

    def test_drops_only_when_clearly_below(self):
        self.city.price_tier = PriceTier.GROWTH
        self.city.save()
        self._traffic(per_day=180)  # 1,260 por semana: debajo de 1,500 pero arriba del 70 % (1,050)
        self.assertEqual(pricing.update_city(self.city, self.today), "")
        self._traffic(per_day=100)  # 700 por semana
        self.assertEqual(pricing.update_city(self.city, self.today), "down")
        self.city.refresh_from_db()
        self.assertEqual(self.city.price_tier, "lanzamiento")

    def test_admin_can_lock_tier(self):
        admin = self.register("jefe")
        User.objects.filter(username="jefe").update(role="admin")
        self.auth(admin)
        res = self.client.post(f"/api/panel/ads/cities/{self.city.id}/tier/", {"tier": "normal"}, format="json")
        self.assertEqual(res.data["pricing"]["tier"], "normal")
        self._traffic(per_day=10)
        self.assertEqual(pricing.update_city(self.city, self.today), "")  # fijado: no baja
        res = self.client.post(f"/api/panel/ads/cities/{self.city.id}/tier/", {"tier": "auto"}, format="json")
        self.assertEqual(res.data["pricing"]["tier"], "lanzamiento")
