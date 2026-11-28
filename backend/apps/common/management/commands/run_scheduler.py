"""
Corre las tareas programadas sin cron (servicio «scheduler» de docker-compose):

- cada 10 minutos: expire_pending_orders (cancela pedidos sin pagar)
- todos los días a las 03:00: notifications_daily (planes por vencer, inventario,
  reembolsos y resultados de anuncios, precio por tráfico de cada ciudad)
- el día 1 de cada mes a las 09:00: send_monthly_reports

Cada tarea se marca en la caché compartida, así que aunque haya dos schedulers no se repite.
Uso:  python manage.py run_scheduler          (se queda corriendo)
      python manage.py run_scheduler --once   (revisa una vez y sale; útil con cron externo)
"""
import logging
import time
from datetime import timedelta

from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone

log = logging.getLogger("yonkeparts.scheduler")

# (nombre, comando, función que da la "llave" del periodo actual o None si todavía no toca)
JOBS = [
    ("expirar-pedidos", "expire_pending_orders", lambda now: now.strftime("%Y%m%d%H") + str(now.minute // 10)),
    ("diario", "notifications_daily", lambda now: now.strftime("%Y%m%d") if now.hour >= 3 else None),
    ("mensual", "send_monthly_reports", lambda now: now.strftime("%Y%m") if now.day == 1 and now.hour >= 9 else None),
]


class Command(BaseCommand):
    help = "Ejecuta las tareas programadas de YonkeParts (deja el proceso corriendo)."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Revisa una vez y termina.")

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("Tareas programadas activas."))
        while True:
            self.tick()
            if options["once"]:
                return
            time.sleep(60)

    def tick(self):
        close_old_connections()
        now = timezone.localtime()
        for name, command, period in JOBS:
            key = period(now)
            # cache.add solo gana una vez por periodo: evita correr dos veces la misma tarea
            if key is None or not cache.add(f"yp:sched:{name}:{key}", now.isoformat(), timeout=int(timedelta(days=40).total_seconds())):
                continue
            started = time.monotonic()
            try:
                call_command(command, stdout=self.stdout)
                log.info("Tarea %s lista en %.1f s", name, time.monotonic() - started)
            except Exception:  # noqa: BLE001  Una tarea con error no debe detener las demás
                log.exception("Falló la tarea %s", name)
