"""Filtros de búsqueda de autopartes."""
import django_filters
from django.db.models import Exists, OuterRef, Q

from .models import Part


class PartFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="filter_q", label="Búsqueda libre")
    category = django_filters.CharFilter(field_name="category__slug")
    make = django_filters.CharFilter(field_name="make__slug")
    model = django_filters.CharFilter(field_name="vehicle_model", lookup_expr="icontains")
    year = django_filters.NumberFilter(method="filter_year")
    condition = django_filters.CharFilter(field_name="condition")
    state = django_filters.CharFilter(field_name="location_state")
    city = django_filters.CharFilter(field_name="location_city", lookup_expr="icontains")
    price_min = django_filters.NumberFilter(field_name="price", lookup_expr="gte")
    price_max = django_filters.NumberFilter(field_name="price", lookup_expr="lte")
    store = django_filters.CharFilter(field_name="store__slug")
    seller = django_filters.CharFilter(field_name="seller__username", lookup_expr="iexact")
    on_offer = django_filters.BooleanFilter(method="filter_on_offer")
    official = django_filters.BooleanFilter(field_name="store__is_official")
    status = django_filters.CharFilter(field_name="status")
    has_location = django_filters.BooleanFilter(method="filter_has_location")

    class Meta:
        model = Part
        fields = []

    def filter_q(self, queryset, name, value):
        """
        Cada palabra (sin acentos, en singular) debe aparecer en el texto de búsqueda de la pieza,
        que ya incluye sinónimos. Las piezas con todas las palabras en el título salen primero.
        """
        from django.db.models import Case, IntegerField, Value, When

        from .search import query_terms

        terms = query_terms(value)
        if not terms:
            return queryset
        for term in terms:
            queryset = queryset.filter(search_text__contains=f" {term}")  # Inicio de palabra: "alter" → alternador
        in_title = Q()
        for term in terms:
            in_title &= Q(search_title__contains=f" {term}")
        return queryset.annotate(
            title_match=Case(When(in_title, then=Value(1)), default=Value(0), output_field=IntegerField())
        )

    def filter_year(self, queryset, name, value):
        year = int(value)
        return queryset.filter(
            Q(year_from__isnull=True) | Q(year_from__lte=year),
            Q(year_to__isnull=True) | Q(year_to__gte=year),
        )

    def filter_has_location(self, queryset, name, value):
        return queryset.filter(address__latitude__isnull=not value)

    def filter_on_offer(self, queryset, name, value):
        from apps.marketing.models import Offer

        active = Exists(Offer.objects.active().filter(part=OuterRef("pk")))
        return queryset.filter(active) if value else queryset.exclude(active)
