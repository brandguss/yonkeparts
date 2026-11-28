"""Rutas principales de la API de YonkeParts."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path

from apps.common import seo


def health(request):
    """Endpoint simple para healthchecks de Docker / plataformas de despliegue."""
    return JsonResponse({"status": "ok"})


def site_config(request):
    """Configuración pública que necesita el frontend (interruptores y precios fijos)."""
    yp = settings.YP
    return JsonResponse({
        "protected_payment": bool(yp["PROTECTED_PAYMENT_ENABLED"]),
        "protected_fee_percent": float(yp["PROTECTED_FEE_PERCENT"]),
        "protected_fee_min": float(yp["PROTECTED_FEE_MIN"]),
        "boost_price": yp["BOOST_PRICE"],
        "boost_days": yp["BOOST_DAYS"],
    })


admin.site.site_header = "YonkeParts · Administración"
admin.site.site_title = "YonkeParts"

urlpatterns = [
    # Admin de Django en /django-admin/ para no chocar con la ruta /admin del frontend
    path("django-admin/", admin.site.urls),
    path("api/health/", health),
    path("api/config/", site_config),
    # Vista previa al compartir (solo robots de redes sociales; ver frontend/nginx.conf) y SEO
    path("seo/partes/<int:pk>", seo.part_share),
    path("seo/tiendas/<slug:slug>", seo.store_share),
    path("seo/paquetes/<int:pk>", seo.bundle_share),
    path("seo/autos/<int:pk>", seo.vehicle_share),
    path("sitemap.xml", seo.sitemap),
    path("robots.txt", seo.robots),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/", include("apps.stores.urls")),
    path("api/", include("apps.catalog.urls")),
    path("api/", include("apps.marketing.urls")),
    path("api/", include("apps.orders.urls")),
    path("api/", include("apps.reviews.urls")),
    path("api/", include("apps.billing.urls")),
    path("api/", include("apps.legal.urls")),
    path("api/", include("apps.notifications.urls")),
    path("api/", include("apps.vehicles.urls")),
    path("api/", include("apps.team.urls")),
    path("api/", include("apps.leads.urls")),
    path("api/", include("apps.ads.urls")),
    path("api/", include("apps.wanted.urls")),
    # Panel de administración (roles admin / moderador)
    path("api/panel/", include("config.panel_urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
