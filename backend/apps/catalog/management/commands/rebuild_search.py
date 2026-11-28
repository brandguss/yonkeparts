"""
Recalcula el texto de búsqueda de todas las piezas.
Úsalo después de cambiar los sinónimos de apps/catalog/search.py:  python manage.py rebuild_search
"""
from django.core.management.base import BaseCommand

from apps.catalog.models import Part


class Command(BaseCommand):
    help = "Recalcula el índice de búsqueda (sin acentos, plurales y sinónimos) de todas las piezas."

    def handle(self, *args, **options):
        count = 0
        for part in Part.objects.select_related("make", "category").iterator(chunk_size=500):
            part.refresh_search()
            Part.objects.filter(pk=part.pk).update(search_title=part.search_title, search_text=part.search_text)
            count += 1
        self.stdout.write(self.style.SUCCESS(f"Índice de búsqueda actualizado en {count} pieza(s)."))
