"""Equipos de tienda: invitar, aceptar, privilegios, asignar pedidos, finanzas y baja."""
from django.test import override_settings

from apps.accounts.models import User
from apps.notifications.models import Notification
from apps.orders.models import Order
from apps.orders.tests import BaseAPITest, fake_image
from apps.catalog.models import Category
from apps.stores.models import Store

from .models import StoreMember


@override_settings(MEDIA_ROOT="/tmp/yp-test-media")
class TeamTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.owner = self.register("dueno")
        self.worker = self.register("chalan")
        self.buyer = self.register("cliente")
        self.part_id = self._publish(self.owner)
        self.store = Store.objects.get(owner__username="dueno")

    def _buy(self):
        self.auth(self.buyer)
        self.client.post("/api/cart/", {"part": self.part_id}, format="json")
        checkout = self.client.post("/api/checkout/").data
        self.client.post(f"/api/checkout/{checkout['payment']['checkout_id']}/pay/", {"token": "tok_approved"}, format="json")
        return checkout["orders"][0]["code"]

    def _hire(self, **perms):
        self.auth(self.owner)
        res = self.client.post(f"/api/team/stores/{self.store.slug}/members/", {"login": "chalan@test.mx", **perms}, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.auth(self.worker)
        res = self.client.post(f"/api/team/invitations/{res.data['id']}/respond/", {"accept": True}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        return StoreMember.objects.get(user__username="chalan")

    def test_invite_accept_and_seat_limit(self):
        member = self._hire()
        self.assertEqual(member.status, "activo")
        self.assertTrue(Notification.objects.filter(user__username="dueno", title__icontains="aceptó").exists())
        # Plan Gratis: 1 persona en el equipo
        self.register("otro")
        self.auth(self.owner)
        res = self.client.post(f"/api/team/stores/{self.store.slug}/members/", {"login": "otro"}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("plan", res.data["detail"])
        # El empleado no puede administrar el equipo
        self.auth(self.worker)
        self.assertEqual(self.client.get(f"/api/team/stores/{self.store.slug}/members/").status_code, 403)

    def test_staff_attends_orders_without_finances(self):
        self._hire()
        code = self._buy()
        self.assertTrue(Notification.objects.filter(user__username="chalan", title__icontains="Nuevo pedido").exists())
        self.auth(self.worker)
        board = self.client.get("/api/orders/team/?scope=unassigned")
        self.assertEqual(board.data["count"], 1)
        # Se lo asigna a sí mismo y lo avanza
        res = self.client.post(f"/api/orders/{code}/assign/", {"user": "me"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["assigned_to_username"], "chalan")
        self.assertIsNone(res.data["commission"])  # Sin privilegio de finanzas
        self.assertNotIn("cancel", res.data["actions"])
        self.assertEqual(self.client.post(f"/api/orders/{code}/advance/").status_code, 200)
        # No puede asignar a otros ni ver finanzas en el tablero
        owner_id = User.objects.get(username="dueno").id
        self.assertEqual(self.client.post(f"/api/orders/{code}/assign/", {"user": owner_id}, format="json").status_code, 400)
        dash = self.client.get(f"/api/team/stores/{self.store.slug}/dashboard/").data
        self.assertNotIn("finances", dash)
        self.assertEqual(dash["mine_open"], 1)
        # El dueño sí ve finanzas y métricas del equipo
        self.auth(self.owner)
        dash = self.client.get(f"/api/team/stores/{self.store.slug}/dashboard/").data
        self.assertIn("finances", dash)
        self.assertEqual(dash["team"][0]["open"], 1)

    def test_finance_privilege_and_baja_unassigns(self):
        member = self._hire(can_view_finances=True, can_manage_parts=True)
        code = self._buy()
        self.auth(self.worker)
        res = self.client.post(f"/api/orders/{code}/assign/", {"user": "me"}, format="json")
        self.assertIsNotNone(res.data["commission"])
        # Publica una pieza para la tienda: el vendedor es el dueño
        res = self.client.post("/api/parts/", {
            "title": "Marcha Sentra", "category": Category.objects.get(slug="sistema-electrico").id,
            "price": "800.00", "stock": 1, "condition": "usado", "store": self.store.id, "uploaded_images": [fake_image()],
        }, format="multipart")
        self.assertEqual(res.status_code, 201, res.data)
        from apps.catalog.models import Part

        part = Part.objects.get(pk=res.data["id"])
        self.assertEqual((part.seller.username, part.created_by.username), ("dueno", "chalan"))
        # Baja: el pedido regresa a sin asignar
        self.auth(self.owner)
        res = self.client.patch(f"/api/team/members/{member.id}/", {"status": "baja"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIsNone(Order.objects.get(code=code).assigned_to)
        self.auth(self.worker)
        self.assertEqual(self.client.post(f"/api/orders/{code}/advance/").status_code, 404)

    def test_champion_shows_on_store(self):
        member = self._hire()
        self.auth(self.owner)
        self.client.patch(f"/api/team/members/{member.id}/", {"is_champion": True, "specialty": "Eléctrico"}, format="json")
        res = self.client.get(f"/api/stores/{self.store.slug}/")
        self.assertEqual(res.data["champions"][0]["username"], "chalan")
