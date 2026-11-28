"""
Recordatorios diarios. Programar una vez al día (cron):  python manage.py notifications_daily
- Plan de pago que vence en 3 días o menos.
- Pedido listo que el comprador no ha recogido en 3 días.
- Inventario: pregunta si se vendió (tuvo contactos) o si sigue disponible (30 días sin cambios)
  y pausa las piezas sin respuesta en 7 días.
- Publicidad: reembolsos, resultados y nivel de precio por tráfico de cada ciudad.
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
        # Inventario al día: "¿ya se vendió?", "¿sigue disponible?" y pausa automática
        from apps.orders.direct import run_availability_checks

        asked, paused = run_availability_checks(now)
        # Publicidad: reembolsa lo no corregido/revisado a tiempo y manda resultados de lo que terminó
        from apps.ads.services import run_daily as ads_daily

        refunded, finished = ads_daily()
        if refunded or finished:
            self.stdout.write(f"Anuncios: {refunded} reembolsado(s), {finished} finalizado(s).")
        # «Busco esta pieza»: vencen las solicitudes de más de 15 días
        from apps.wanted.services import expire_old

        expired = expire_old()
        if expired:
            self.stdout.write(f"Piezas buscadas vencidas: {expired}.")
        # Precio de la publicidad según el tráfico de cada ciudad
        from apps.ads.pricing import run_daily as pricing_daily

        for city, change in pricing_daily().items():
            self.stdout.write(f"Precio de publicidad en {city}: {change}.")
        self.stdout.write(self.style.SUCCESS(f"{count} recordatorio(s), {asked} pregunta(s) de disponibilidad, {paused} pieza(s) pausada(s)."))
