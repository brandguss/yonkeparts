"""
Cancela pedidos que se quedaron sin pagar más de PENDING_ORDER_TTL_MINUTES.
Programar con cron (ej. cada 15 min):  python manage.py expire_pending_orders
"""
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.orders.models import Order, OrderEvent


class Command(BaseCommand):
    help = "Cancela pedidos pendientes de pago vencidos."

    def handle(self, *args, **options):
        limit = timezone.now() - timedelta(minutes=settings.YP["PENDING_ORDER_TTL_MINUTES"])
        expired = Order.objects.filter(status=Order.Status.PENDING, created_at__lt=limit)
        count = 0
        for order in expired:
            order.status = Order.Status.CANCELLED
            order.cancelled_at = timezone.now()
            order.cancel_reason = "Tiempo de pago vencido"
            order.save(update_fields=["status", "cancelled_at", "cancel_reason", "updated_at"])
            OrderEvent.objects.create(order=order, status=order.status, note="Cancelado por falta de pago.")
            count += 1
        self.stdout.write(self.style.SUCCESS(f"{count} pedido(s) vencido(s) cancelado(s)."))
