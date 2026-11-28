"""Pruebas de aceptación de términos, re-aceptación, ARCO y exportación de datos."""
from django.core.cache import cache
from django.core.management import call_command
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.legal.models import ArcoRequest, Consent, LegalDocument


class LegalTests(APITestCase):
    def setUp(self):
        cache.clear()
        call_command("seed_catalog", verbosity=0)

    def _register(self, username="titular", **extra):
        payload = {
            "username": username, "email": f"{username}@test.mx",
            "password": "Pieza$egura2026", "password2": "Pieza$egura2026", **extra,
        }
        return self.client.post("/api/auth/register/", payload, format="json")

    def test_signup_requires_acceptance_and_records_consent(self):
        res = self._register()
        self.assertEqual(res.status_code, 400)
        self.assertIn("accept_terms", res.data)
        res = self._register(accept_terms=True, marketing_opt_in=True)
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["user"]["pending_legal"], [])
        user = User.objects.get(username="titular")
        self.assertTrue(user.marketing_opt_in)
        consents = Consent.objects.filter(user=user)
        self.assertEqual({c.document.kind for c in consents}, {"terminos", "privacidad"})
        self.assertEqual(consents.first().ip_address, "127.0.0.1")

    def test_new_version_forces_reacceptance_and_blocks_checkout(self):
        token = self._register(accept_terms=True).data["tokens"]["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        LegalDocument.objects.create(kind="terminos", version="9.9", title="Términos", content="Nuevo", is_current=True)
        me = self.client.get("/api/auth/me/").data
        self.assertEqual([d["version"] for d in me["pending_legal"]], ["9.9"])
        self.assertTrue(me["pending_legal"][0]["is_update"])
        self.assertEqual(self.client.post("/api/checkout/").status_code, 403)
        self.assertEqual(self.client.post("/api/legal/accept/", {"accept": True}, format="json").status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me/").data["pending_legal"], [])
        # Ya aceptó: el checkout pasa la validación legal (falla solo porque el carrito está vacío)
        self.assertEqual(self.client.post("/api/checkout/").status_code, 400)

    def test_documents_render_identity(self):
        doc = self.client.get("/api/legal/privacidad/").data
        self.assertEqual(doc["version"], "1.4")
        self.assertIn("Mi garage", self.client.get("/api/legal/terminos/").data["content"])
        self.assertIn("Secretaría Anticorrupción y Buen Gobierno", doc["content"])
        self.assertNotIn("{{", doc["content"])

    def test_arco_request_export_and_cancellation(self):
        token = self._register(accept_terms=True, marketing_opt_in=True).data["tokens"]["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        export = self.client.get("/api/legal/my-data/")
        self.assertEqual(export.status_code, 200)
        self.assertEqual(export.json()["perfil"]["usuario"], "titular")
        res = self.client.post("/api/legal/arco/", {
            "full_name": "Juan Titular", "email": "titular@test.mx", "right": "cancelacion",
            "description": "Quiero que eliminen mi cuenta y todos mis datos personales.",
        }, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(res.data["folio"].startswith("ARCO-"))
        arco = ArcoRequest.objects.get()
        self.assertGreater(arco.due_date, arco.created_at.date())

        admin = User.objects.create_user("jefa", "jefa@test.mx", "x", role="admin")
        self.client.force_authenticate(admin)
        res = self.client.post(f"/api/panel/arco/{arco.id}/respond/", {
            "status": "atendida", "response": "Eliminamos tus datos.", "anonymize": True,
        }, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        user = User.objects.get(pk=arco.user_id)
        self.assertFalse(user.is_active)
        self.assertTrue(user.username.startswith("eliminado-"))
        self.assertEqual(user.phone, "")
