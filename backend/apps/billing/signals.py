"""Cada cargo nuevo se factura solo (si el vendedor lo pidió) y cada reembolso cancela su factura."""
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Charge


@receiver(post_save, sender=Charge)
def invoice_new_charge(sender, instance, created, **kwargs):
    if not created:
        return
    from . import invoicing

    # Después de confirmar la transacción: si el pago se deshace, no se factura
    if instance.amount > 0:
        transaction.on_commit(lambda: invoicing.auto_invoice(instance))
    else:
        transaction.on_commit(lambda: invoicing.cancel_for_refund(instance))
