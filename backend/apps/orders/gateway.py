"""
Pasarela de pagos.

Por ahora solo existe MockGateway (pruebas). El frontend "tokeniza" la tarjeta de prueba
(igual que Stripe.js / Mercado Pago) y aquí solo llega un token: el número de tarjeta
NUNCA viaja ni se guarda en el backend.

Para conectar una pasarela real (Stripe, Mercado Pago, Conekta, OpenPay):
  1. Crea una clase con el mismo método `charge(amount, token, description)`.
  2. Regístrala en GATEWAYS y pon PAYMENT_GATEWAY=<nombre> en el .env.
  3. En producción, confirma el pago con el webhook del proveedor.
"""
import secrets
from dataclasses import dataclass

from django.conf import settings


@dataclass
class ChargeResult:
    approved: bool
    reference: str = ""
    message: str = ""


class MockGateway:
    name = "mock"

    # Tokens que genera el frontend a partir de las tarjetas de prueba
    TEST_TOKENS = {
        "tok_approved": (True, "Pago aprobado."),
        "tok_declined": (False, "Tarjeta rechazada por el banco emisor."),
        "tok_insufficient_funds": (False, "Fondos insuficientes."),
        "tok_expired_card": (False, "La tarjeta está vencida."),
    }

    def charge(self, amount, token, description=""):
        approved, message = self.TEST_TOKENS.get(token, (False, "Token de pago inválido."))
        reference = f"mock_{secrets.token_hex(8)}" if approved else ""
        return ChargeResult(approved=approved, reference=reference, message=message)

    def refund(self, reference, amount):
        return ChargeResult(approved=True, reference=f"refund_{secrets.token_hex(6)}", message="Reembolso simulado.")


GATEWAYS = {"mock": MockGateway}


def get_gateway():
    return GATEWAYS.get(settings.PAYMENT_GATEWAY, MockGateway)()
