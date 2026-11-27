"""Rutas del panel de administración (/api/panel/...)."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.accounts.panel_views import AdminStatsView, AdminUserViewSet
from apps.billing.views import RevenueView
from apps.legal.views import AdminArcoViewSet
from apps.marketing.views import AdminBannerViewSet
from apps.orders.views import AdminOrderViewSet
from apps.reviews.views import AdminReportViewSet, AdminReviewViewSet
from apps.stores.views import AdminStoreViewSet

router = DefaultRouter()
router.register("users", AdminUserViewSet, basename="panel-users")
router.register("stores", AdminStoreViewSet, basename="panel-stores")
router.register("banners", AdminBannerViewSet, basename="panel-banners")
router.register("reports", AdminReportViewSet, basename="panel-reports")
router.register("reviews", AdminReviewViewSet, basename="panel-reviews")
router.register("orders", AdminOrderViewSet, basename="panel-orders")
router.register("arco", AdminArcoViewSet, basename="panel-arco")

urlpatterns = [
    path("stats/", AdminStatsView.as_view(), name="panel-stats"),
    path("revenue/", RevenueView.as_view(), name="panel-revenue"),
    path("", include(router.urls)),
]
