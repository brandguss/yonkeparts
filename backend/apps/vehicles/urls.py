from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import GarageViewSet, VehicleListingViewSet, VehicleMetaView

router = DefaultRouter()
router.register("garage", GarageViewSet, basename="garage")
router.register("vehicles", VehicleListingViewSet, basename="vehicle")

urlpatterns = [
    path("vehicles/meta/", VehicleMetaView.as_view(), name="vehicles-meta"),
    path("", include(router.urls)),
]
