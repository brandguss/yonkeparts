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
        # Cada palabra debe aparecer en algún campo relevante
        for term in value.split()[:8]:
            queryset = queryset.filter(
                Q(title__icontains=term)
                | Q(description__icontains=term)
                | Q(vehicle_model__icontains=term)
                | Q(part_number__icontains=term)
                | Q(make__name__icontains=term)
                | Q(category__name__icontains=term)
            )
        return queryset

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
