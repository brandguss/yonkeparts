from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import BundleViewSet, CatalogMetaView, PartImportView, PartViewSet

router = DefaultRouter()
router.register("parts", PartViewSet, basename="part")
router.register("bundles", BundleViewSet, basename="bundle")

urlpatterns = [
    path("catalog/meta/", CatalogMetaView.as_view(), name="catalog-meta"),
    path("parts/import/", PartImportView.as_view(), name="part-import"),
    path("", include(router.urls)),
]
