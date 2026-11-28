"""Ventas por fuera, confirmación del comprador, reseña de trato directo y recordatorios de inventario."""
from datetime import timedelta
from decimal import Decimal

from django.test import override_settings
from django.utils import timezone

from apps.catalog.models import Bundle, BundleItem, Part
from apps.leads.models import LeadEvent
from apps.notifications.models import Notification
from apps.reviews.models import Review
from apps.stores.models import Store

from .direct import run_availability_checks
from .models import DirectSale
from .tests import BaseAPITest


@override_settings(MEDIA_ROOT="/tmp/yp-test-media")
class DirectSaleTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.seller = self.register("yonke")
        self.buyer = self.register("cliente")
        self.part_id = self._publish(self.seller)
        Part.objects.filter(pk=self.part_id).update(stock=3)
        self.store = Store.objects.get(owner__username="yonke")

    def test_register_confirm_review_and_undo(self):
        self.auth(self.seller)
        with self.captureOnCommitCallbacks(execute=True):
            res = self.client.post("/api/direct-sales/", {"part": self.part_id, "quantity": 2, "unit_price": "1,800", "buyer": "cliente"}, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual((res.data["buyer_status"], Decimal(res.data["unit_price"])), ("pendiente", Decimal("1800")))
        self.assertEqual(Part.objects.get(pk=self.part_id).stock, 1)
        # No se puede vender más de lo que hay
        self.assertEqual(self.client.post("/api/direct-sales/", {"part": self.part_id, "quantity": 5}, format="json").status_code, 400)
        # El comprador recibe la pregunta, confirma y su reseña sale como trato directo
        self.assertTrue(Notification.objects.filter(user__username="cliente", title__icontains="¿Compraste").exists())
        self.auth(self.buyer)
        pending = self.client.get("/api/direct-sales/to-confirm/").data
        self.assertEqual(len(pending), 1)
        self.assertEqual(self.client.post(f"/api/direct-sales/{res.data['id']}/respond/", {"accept": True}, format="json").status_code, 200)
        review = self.client.post("/api/reviews/", {"part": self.part_id, "rating": 5, "comment": "Bien"}, format="json")
        self.assertEqual(review.status_code, 201, review.data)
        self.assertTrue(Review.objects.get(pk=review.data["id"]).direct_deal)
        # Deshacer regresa la existencia
        self.auth(self.seller)
        self.assertEqual(self.client.post(f"/api/direct-sales/{res.data['id']}/undo/").status_code, 200)
        self.assertEqual(Part.objects.get(pk=self.part_id).stock, 3)

    def test_sold_out_marks_sold_and_bundle_moves_stock(self):
        p = Part.objects.get(pk=self.part_id)
        other = Part.objects.create(seller=p.seller, store=self.store, title="Filtro de aceite", category=p.category,
                                    price=Decimal("150"), stock=4, address=p.address)
        bundle = Bundle.objects.create(seller=p.seller, store=self.store, title="Afinación", price=Decimal("1000"))
        BundleItem.objects.create(bundle=bundle, part=p, quantity=1)
        BundleItem.objects.create(bundle=bundle, part=other, quantity=2)
        self.auth(self.seller)
        res = self.client.post("/api/direct-sales/", {"bundle": bundle.id, "quantity": 2}, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        p.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual((p.stock, other.stock), (1, 0))
        self.assertEqual(other.status, "vendida")
        # Un desconocido no puede registrar ventas de esta tienda
        self.auth(self.buyer)
        self.assertEqual(self.client.post("/api/direct-sales/", {"part": self.part_id}, format="json").status_code, 400)

    def test_availability_checks_ask_pause_and_reactivate(self):
        part = Part.objects.get(pk=self.part_id)
        old = timezone.now() - timedelta(days=40)
        Part.objects.filter(pk=part.pk).update(updated_at=old, created_at=old)
        asked, paused = run_availability_checks()
        self.assertEqual((asked, paused), (1, 0))
        self.assertTrue(Notification.objects.filter(user=part.seller, title__icontains="¿Sigue disponible").exists())
        # 8 días sin respuesta: se pausa sola
        later = timezone.now() + timedelta(days=8)
        asked, paused = run_availability_checks(now=later)
        part.refresh_from_db()
        self.assertEqual((paused, part.status, part.auto_paused), (1, "pausada", True))
        # "Sigue disponible" la reactiva
        self.auth(self.seller)
        res = self.client.post(f"/api/parts/{part.id}/still-available/")
        self.assertEqual(res.data, {"status": "activa", "auto_paused": False})

    def test_contacts_trigger_sold_question(self):
        part = Part.objects.get(pk=self.part_id)
        six = timezone.now() - timedelta(days=6)
        Part.objects.filter(pk=part.pk).update(updated_at=six, created_at=six)
        event = LeadEvent.objects.create(kind="whatsapp", seller=part.seller, part=part, visitor="x")
        LeadEvent.objects.filter(pk=event.pk).update(created_at=timezone.now() - timedelta(days=4))
        asked, _ = run_availability_checks()
        self.assertEqual(asked, 1)
        self.assertTrue(Notification.objects.filter(user=part.seller, title__icontains="¿Ya vendiste").exists())
        # La venta registrada cuenta en estadísticas
        self.auth(self.seller)
        self.client.post("/api/direct-sales/", {"part": self.part_id}, format="json")
        stats = self.client.get("/api/leads/stats/").data
        self.assertEqual(stats["sales"]["direct"], 1)
        self.assertEqual(DirectSale.objects.count(), 1)
