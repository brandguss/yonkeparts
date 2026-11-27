from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import HomeView, OfferViewSet

router = DefaultRouter()
router.register("offers", OfferViewSet, basename="offer")

urlpatterns = [
    path("home/", HomeView.as_view(), name="home"),
    path("", include(router.urls)),
]
