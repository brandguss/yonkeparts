"""Facturación de los pagos a YonkeParts: datos fiscales, factura automática, a petición y cancelación por reembolso."""
from decimal import Decimal

from apps.accounts.models import User
from apps.orders.tests import BaseAPITest

from .models import Charge, Invoice


class InvoicingTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.token = self.register("refaccionaria")
        self.user = User.objects.get(username="refaccionaria")
        self.auth(self.token)

    def _fiscal(self, **extra):
        data = {"rfc": "rea-950101-ab1", "legal_name": "Refacciones El Abuelo, S.A. de C.V.", "tax_regime": "601",
                "zip_code": "32000", "auto_invoice": True, **extra}
        return self.client.put("/api/billing/fiscal/", data, format="json")

    def _charge(self, amount="199", reference="mock_abc"):
        with self.captureOnCommitCallbacks(execute=True):
            return Charge.objects.create(user=self.user, kind="suscripcion", description="Plan Pro (30 días)",
                                         amount=Decimal(amount), provider_reference=reference)

    def test_fiscal_data_is_validated_and_cleaned(self):
        self.assertEqual(self._fiscal(rfc="123").status_code, 400)
        self.assertIn("régimen", self._fiscal(tax_regime="626").data["detail"])  # RFC de empresa con régimen de persona
        res = self._fiscal()
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data["rfc"], res.data["legal_name"]), ("REA950101AB1", "REFACCIONES EL ABUELO"))

    def test_auto_invoice_download_and_cancel_on_refund(self):
        self._fiscal()
        charge = self._charge()
        invoice = Invoice.objects.get(charge=charge)
        self.assertEqual((invoice.status, invoice.rfc), ("emitida", "REA950101AB1"))
        pdf = self.client.get(f"/api/billing/invoices/{invoice.id}/pdf/")
        self.assertEqual((pdf.status_code, pdf["Content-Type"]), (200, "application/pdf"))
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        # Otro usuario no puede descargarla
        self.auth(self.register("curioso"))
        self.assertEqual(self.client.get(f"/api/billing/invoices/{invoice.id}/xml/").status_code, 404)
        # Reembolso: la factura se cancela
        self._charge(amount="-199", reference="refund:mock_abc")
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, "cancelada")

    def test_request_invoice_later(self):
        charge = self._charge()
        self.assertFalse(Invoice.objects.filter(charge=charge).exists())  # Sin datos fiscales no se factura
        self.assertEqual(self.client.post(f"/api/billing/charges/{charge.id}/invoice/").status_code, 400)
        self._fiscal(auto_invoice=False)
        res = self.client.post(f"/api/billing/charges/{charge.id}/invoice/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["invoice"]["status"], "emitida")
        self.assertEqual(self.client.post(f"/api/billing/charges/{charge.id}/invoice/").status_code, 400)  # Ya tiene
        me = self.client.get("/api/billing/me/").data
        self.assertEqual(me["fiscal"]["rfc"], "REA950101AB1")
        self.assertEqual(me["charges"][0]["invoice"]["status"], "emitida")


class RevenueTests(BaseAPITest):
    """La página de Ingresos del admin (la encontró rota la prueba automática del navegador)."""

    def test_revenue_with_paid_orders(self):
        from django.conf import settings
        from django.test import override_settings

        with override_settings(MEDIA_ROOT="/tmp/yp-test-media", YP={**settings.YP, "PROTECTED_PAYMENT_ENABLED": True}):
            part_id = self._publish(self.register("vende"))
            self.auth(self.register("compra"))
            self.client.post("/api/cart/", {"part": part_id}, format="json")
            checkout = self.client.post("/api/checkout/", format="json").data
            self.client.post(f"/api/checkout/{checkout['payment']['checkout_id']}/pay/", {"token": "tok_approved", "card_last4": "4242"}, format="json")
        User.objects.filter(username="compra").update(role="admin")
        res = self.client.get("/api/panel/revenue/?days=30")
        self.assertEqual(res.status_code, 200)
        self.assertGreater(float(res.data["gmv"]), 0)
