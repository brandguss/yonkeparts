"""
Envía el reporte del mes anterior a quien tenga actividad y lo tenga activado.
Programar el día 1 de cada mes (cron):  python manage.py send_monthly_reports
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db.models import Count, Sum
from django.utils import timezone

from apps.notifications.models import Notification, NotificationPreference
from apps.notifications.services import notify

MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


class Command(BaseCommand):
    help = "Envía el reporte mensual a compradores y vendedores."

    def add_arguments(self, parser):
        parser.add_argument("--month", help="AAAA-MM (por defecto, el mes anterior)")

    def handle(self, *args, **options):
        from apps.catalog.models import Part
        from apps.orders.models import Order

        today = timezone.localdate()
        if options.get("month"):
            year, month = map(int, options["month"].split("-"))
        else:
            last = today.replace(day=1) - timedelta(days=1)
            year, month = last.year, last.month
        start = timezone.make_aware(timezone.datetime(year, month, 1))
        end = timezone.make_aware(timezone.datetime(year + (month == 12), month % 12 + 1, 1))
        month_name = f"{MONTHS[month - 1]} {year}"
        paid = Order.objects.filter(status__in=Order.PAID_STATUSES, paid_at__gte=start, paid_at__lt=end)

        sent = 0
        for user in get_user_model().objects.filter(is_active=True):
            if not NotificationPreference.for_user(user).email_monthly:
                continue
            sales = paid.filter(seller=user).aggregate(
                count=Count("id"), total=Sum("total"), commission=Sum("commission_amount"), payout=Sum("seller_payout")
            )
            purchases = paid.filter(buyer=user).aggregate(count=Count("id"), total=Sum("total"))
            alerts = user.saved_searches.filter(last_match_at__gte=start, last_match_at__lt=end).count()
            # Contactos del mes: la prueba de valor del modelo de anuncios
            from apps.leads.models import LeadEvent

            month_leads = LeadEvent.objects.filter(seller=user, created_at__gte=start, created_at__lt=end)
            leads = dict(month_leads.values_list("kind").annotate(c=Count("id")))
            leads["contacts"] = sum(leads.get(k, 0) for k in LeadEvent.CONTACT_KINDS)
            from apps.orders.models import DirectSale

            leads["direct_sales"] = DirectSale.objects.filter(
                seller=user, created_at__gte=start, created_at__lt=end, undone_at__isnull=True
            ).count()
            if not (sales["count"] or purchases["count"] or alerts or leads["contacts"] or leads.get("vista")):
                continue
            parts = Part.objects.filter(seller=user, status="activa")
            notify(
                user, Notification.Kind.ACCOUNT, f"Tu resumen de {month_name}",
                f"Contactos: {leads['contacts']} · Ventas protegidas: {sales['count']} · Compras: {purchases['count']}", link="/panel", icon="fa-chart-line",
                email={
                    "template": "monthly", "subject": f"Tu resumen de {month_name}", "pref": "email_monthly",
                    "context": {
                        "month_name": month_name, "sales": sales, "purchases": purchases, "alerts_matches": alerts,
                        "leads": leads,
                        "active_parts": parts.count(), "views": parts.aggregate(v=Sum("views_count"))["v"] or 0,
                        "top_parts": parts.order_by("-views_count")[:3],
                    },
                },
            )
            sent += 1
        self.stdout.write(self.style.SUCCESS(f"Reporte de {month_name} enviado a {sent} usuario(s)."))
