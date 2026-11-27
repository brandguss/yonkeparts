"""
Recordatorios diarios. Programar una vez al día (cron):  python manage.py notifications_daily
- Plan de pago que vence en 3 días o menos.
- Pedido listo que el comprador no ha recogido en 3 días.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.notifications.models import Notification
from apps.notifications.services import notify


def _already(user, title, days=5):
    return Notification.objects.filter(user=user, title=title, created_at__gte=timezone.now() - timedelta(days=days)).exists()


class Command(BaseCommand):
    help = "Envía recordatorios de vencimiento de plan y pedidos sin recoger."

    def handle(self, *args, **options):
        from apps.billing.models import Subscription
        from apps.orders.models import Order

        now = timezone.now()
        count = 0
        for sub in Subscription.objects.filter(current_period_end__gt=now, current_period_end__lte=now + timedelta(days=3)).select_related("user", "plan"):
            title = f"Tu plan {sub.plan.name} vence pronto"
            if _already(sub.user, title):
                continue
            notify(
                sub.user, Notification.Kind.PLAN, title,
                f"Vence el {timezone.localtime(sub.current_period_end):%d/%m/%Y}. No se renueva solo: paga otro mes para conservar tus beneficios.",
                link="/panel/plan", icon="fa-bolt",
                email={"template": "generic", "subject": title, "pref": "email_sales", "context": {}},
            )
            count += 1
        for order in Order.objects.filter(status=Order.Status.READY, ready_at__lte=now - timedelta(days=3)).select_related("buyer"):
            title = f"Tu pedido {order.code} te espera"
            if _already(order.buyer, title, days=3):
                continue
            notify(
                order.buyer, Notification.Kind.PURCHASE, title,
                "Tu pieza está lista desde hace unos días. Recógela pronto: después de 7 días el vendedor puede cancelar el pedido.",
                link=f"/pedidos/{order.code}", icon="fa-clock",
                email={"template": "generic", "subject": title, "pref": "email_purchases", "context": {}},
            )
            count += 1
        self.stdout.write(self.style.SUCCESS(f"{count} recordatorio(s) enviado(s)."))
