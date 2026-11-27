from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """Paginación estándar: ?page=2&page_size=24 (máx. 60)."""

    page_size = 12
    page_size_query_param = "page_size"
    max_page_size = 200
