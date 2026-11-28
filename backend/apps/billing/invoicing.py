"""
Facturación (CFDI 4.0) de lo que los vendedores le pagan a YonkeParts: planes, destacados y publicidad.

Proveedores (settings.INVOICING["PROVIDER"]):
- "mock": de prueba. Genera un folio falso y un PDF que dice «sin validez fiscal». Es el de desarrollo.
- "facturapi": timbra de verdad con Facturapi (facturapi.io). Requiere FACTURAPI_KEY de la organización
  emisora con su CSD cargado. Las claves de producto/servicio del SAT se configuran en settings
  (el contador debe confirmarlas).

Reglas:
- Si el vendedor guardó sus datos fiscales con «facturar automáticamente», cada pago se factura solo.
- Si no, puede pedir la factura de un pago de los últimos 30 días desde «Mi plan».
- Si un pago se reembolsa (anuncio no aprobado), su factura se cancela.
- Pagos sin datos fiscales los cubre la factura global a público en general que hace el contador.
"""
import logging
import re
import secrets
import uuid
from datetime import timedelta
from io import BytesIO

from django.conf import settings
from django.utils import timezone

from .models import Charge, FiscalProfile, Invoice

log = logging.getLogger(__name__)

RFC_RE = re.compile(r"^([A-ZÑ&]{3,4})(\d{6})([A-Z0-9]{3})$")
REQUEST_DAYS = 30


class InvoiceError(Exception):
    pass


def clean_rfc(value):
    rfc = re.sub(r"[\s-]", "", str(value or "")).upper()
    if not RFC_RE.match(rfc):
        raise InvoiceError("El RFC no tiene el formato correcto (12 caracteres para empresas, 13 para personas).")
    return rfc


def validate_profile(data):
    """Valida y limpia los datos fiscales antes de guardarlos."""
    rfc = clean_rfc(data.get("rfc"))
    legal_name = " ".join(str(data.get("legal_name") or "").upper().split())
    if len(legal_name) < 3:
        raise InvoiceError("Escribe la razón social tal como aparece en tu Constancia de Situación Fiscal.")
    # CFDI 4.0: la razón social va sin el régimen societario ("S.A. DE C.V.")
    legal_name = re.sub(r",?\s+(S\.?\s?A\.?|S\.?\s?DE\s?R\.?L\.?|S\.?\s?C\.?)(\s+DE\s+C\.?\s?V\.?)?\.?$", "", legal_name).strip()
    zip_code = str(data.get("zip_code") or "").strip()
    if not re.fullmatch(r"\d{5}", zip_code):
        raise InvoiceError("El código postal fiscal debe tener 5 números.")
    regime = data.get("tax_regime")
    if regime not in FiscalProfile.Regime.values:
        raise InvoiceError("Elige tu régimen fiscal.")
    # Personas morales (RFC de 12) no tienen regímenes de persona física y viceversa
    moral_regimes = {"601", "603"}
    if (len(rfc) == 12) != (regime in moral_regimes):
        raise InvoiceError("El régimen fiscal no corresponde al tipo de RFC (empresa o persona).")
    use = data.get("cfdi_use") or FiscalProfile.Use.GASTOS
    if regime == "616":
        use = FiscalProfile.Use.SIN_EFECTOS  # Sin obligaciones fiscales solo admite S01
    return {
        "rfc": rfc, "legal_name": legal_name, "zip_code": zip_code, "tax_regime": regime, "cfdi_use": use,
        "email": (data.get("email") or "").strip(), "auto_invoice": str(data.get("auto_invoice", True)).lower() not in ("false", "0", ""),
    }


# ---------------------------------------------------------------------------
# Proveedores
# ---------------------------------------------------------------------------
class MockInvoicer:
    name = "mock"

    def issue(self, charge, profile):
        return {"id": f"mock_{secrets.token_hex(8)}", "uuid": str(uuid.uuid4()).upper()}

    def cancel(self, invoice):
        return True

    def download(self, invoice, kind):
        if kind == "xml":
            xml = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                "<!-- Factura de PRUEBA generada por YonkeParts: sin validez fiscal -->\n"
                f'<cfdi:Comprobante Version="4.0" Total="{invoice.total}" Moneda="MXN">\n'
                f'  <cfdi:Receptor Rfc="{invoice.rfc}"/>\n'
                f'  <cfdi:Concepto Descripcion="{invoice.charge.description}" Importe="{invoice.total}"/>\n'
                f'  <tfd:TimbreFiscalDigital UUID="{invoice.uuid}"/>\n'
                "</cfdi:Comprobante>\n"
            )
            return xml.encode(), "application/xml"
        return _mock_pdf(invoice), "application/pdf"


class FacturapiInvoicer:
    name = "facturapi"
    BASE = "https://www.facturapi.io/v2"

    def __init__(self):
        self.key = settings.INVOICING["FACTURAPI_KEY"]
        if not self.key:
            raise InvoiceError("Falta FACTURAPI_KEY para facturar.")

    def _request(self, method, path, **kwargs):
        import requests

        res = requests.request(method, f"{self.BASE}{path}", auth=(self.key, ""), timeout=30, **kwargs)
        if res.status_code >= 400:
            try:
                message = res.json().get("message", res.text)
            except ValueError:
                message = res.text
            raise InvoiceError(f"El SAT/Facturapi respondió: {message}"[:480])
        return res

    def issue(self, charge, profile):
        cfg = settings.INVOICING
        payload = {
            "customer": {
                "legal_name": profile.legal_name, "tax_id": profile.rfc, "tax_system": profile.tax_regime,
                "email": profile.email or charge.user.email, "address": {"zip": profile.zip_code},
            },
            "items": [{
                "quantity": 1,
                "product": {
                    "description": charge.description,
                    "product_key": cfg["PRODUCT_KEYS"].get(charge.kind, cfg["PRODUCT_KEYS"]["default"]),
                    "unit_key": "E48",  # Unidad de servicio
                    "price": float(charge.amount),
                    "tax_included": True,  # Los precios de YonkeParts ya incluyen IVA
                },
            }],
            "use": profile.cfdi_use,
            "payment_form": cfg["PAYMENT_FORM"],
            "payment_method": "PUE",
        }
        data = self._request("POST", "/invoices", json=payload).json()
        if profile.email or charge.user.email:
            try:
                self._request("POST", f"/invoices/{data['id']}/email", json={"email": profile.email or charge.user.email})
            except InvoiceError:
                log.warning("No se pudo enviar por correo la factura %s", data["id"])
        return {"id": data["id"], "uuid": data.get("uuid", "")}

    def cancel(self, invoice):
        # Motivo 02: comprobante emitido con errores sin relación (el pago se reembolsó)
        self._request("DELETE", f"/invoices/{invoice.provider_id}", params={"motive": "02"})
        return True

    def download(self, invoice, kind):
        res = self._request("GET", f"/invoices/{invoice.provider_id}/{kind}")
        return res.content, "application/pdf" if kind == "pdf" else "application/xml"


PROVIDERS = {"mock": MockInvoicer, "facturapi": FacturapiInvoicer}


def get_invoicer(name=None):
    name = name or settings.INVOICING["PROVIDER"]
    try:
        return PROVIDERS[name]()
    except KeyError:
        raise InvoiceError(f"Proveedor de facturación desconocido: {name}") from None


def _mock_pdf(invoice):
    """PDF sencillo para el modo de prueba (Pillow, sin dependencias extra)."""
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (1240, 1754), "white")  # A4 a 150 dpi
    draw = ImageDraw.Draw(img)
    lines = [
        ("YonkeParts", 48), ("FACTURA DE PRUEBA · SIN VALIDEZ FISCAL", 30), ("", 20),
        (f"Folio fiscal: {invoice.uuid}", 26), (f"Fecha: {timezone.localtime(invoice.created_at):%d/%m/%Y %H:%M}", 26),
        (f"Receptor RFC: {invoice.rfc}", 26), ("", 20),
        (f"Concepto: {invoice.charge.description}", 26), (f"Total (IVA incluido): ${invoice.total:,.2f} MXN", 30),
        ("", 20), ("Para facturas reales configura INVOICING_PROVIDER=facturapi y FACTURAPI_KEY.", 22),
    ]
    y = 120
    for text, size in lines:
        draw.text((100, y), text, fill=(29, 33, 40), font_size=size)
        y += size + 28
    buf = BytesIO()
    img.save(buf, "PDF", resolution=150)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Casos de uso
# ---------------------------------------------------------------------------
def can_request(charge):
    if charge.amount <= 0:
        return False, "Los reembolsos no se facturan."
    invoice = getattr(charge, "invoice", None)
    if invoice and invoice.status == Invoice.Status.ISSUED:
        return False, "Este pago ya tiene factura."
    if invoice and invoice.status == Invoice.Status.CANCELLED:
        return False, "Este pago se reembolsó y su factura se canceló."
    if charge.created_at < timezone.now() - timedelta(days=REQUEST_DAYS):
        return False, f"Solo se pueden facturar pagos de los últimos {REQUEST_DAYS} días."
    return True, ""


def issue_for_charge(charge, *, raise_errors=False):
    """Factura un cargo. Guarda el error si el SAT lo rechaza para poder reintentar."""
    from apps.notifications.models import Notification
    from apps.notifications.services import notify

    profile = FiscalProfile.objects.filter(user=charge.user).first()
    if not profile:
        raise InvoiceError("Primero guarda tus datos fiscales.")
    ok, reason = can_request(charge)
    if not ok:
        raise InvoiceError(reason)
    invoice = getattr(charge, "invoice", None) or Invoice(charge=charge, user=charge.user)
    invoice.provider, invoice.rfc, invoice.total = settings.INVOICING["PROVIDER"], profile.rfc, charge.amount
    try:
        result = get_invoicer().issue(charge, profile)
    except InvoiceError as exc:
        invoice.status, invoice.error = Invoice.Status.ERROR, str(exc)[:500]
        invoice.save()
        notify(charge.user, Notification.Kind.PLAN, "No pudimos timbrar tu factura",
               f"{invoice.error} Revisa tus datos fiscales y vuelve a intentarlo en Mi plan.", link="/panel/plan", icon="fa-file-invoice")
        if raise_errors:
            raise
        return invoice
    invoice.status, invoice.error = Invoice.Status.ISSUED, ""
    invoice.provider_id, invoice.uuid = result["id"], result["uuid"]
    invoice.save()
    notify(charge.user, Notification.Kind.PLAN, "Tu factura está lista",
           f"{charge.description}: ${charge.amount:,.2f}. Descárgala en PDF o XML desde Mi plan.", link="/panel/plan", icon="fa-file-invoice")
    return invoice


def auto_invoice(charge):
    """Se llama al registrar un cargo: factura solo si el vendedor lo pidió."""
    if charge.amount <= 0 or not charge.user_id:
        return None
    profile = FiscalProfile.objects.filter(user_id=charge.user_id, auto_invoice=True).first()
    if not profile:
        return None
    try:
        return issue_for_charge(charge)
    except InvoiceError:
        return None


def cancel_for_refund(refund_charge):
    """Un reembolso («refund:<referencia>») cancela la factura del cargo original."""
    ref = refund_charge.provider_reference or ""
    if refund_charge.amount >= 0 or not ref.startswith("refund:"):
        return None
    original = Charge.objects.filter(provider_reference=ref.split(":", 1)[1], amount__gt=0).first()
    invoice = getattr(original, "invoice", None) if original else None
    if not invoice or invoice.status != Invoice.Status.ISSUED:
        return None
    try:
        get_invoicer(invoice.provider).cancel(invoice)
    except InvoiceError as exc:
        log.error("No se pudo cancelar la factura %s: %s", invoice.uuid, exc)
        return None
    invoice.status, invoice.cancelled_at = Invoice.Status.CANCELLED, timezone.now()
    invoice.save(update_fields=["status", "cancelled_at", "updated_at"])
    return invoice


def download(invoice, kind):
    if kind not in ("pdf", "xml") or invoice.status == Invoice.Status.ERROR:
        raise InvoiceError("Archivo no disponible.")
    return get_invoicer(invoice.provider).download(invoice, kind)

