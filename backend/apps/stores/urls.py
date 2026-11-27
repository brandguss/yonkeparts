from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import FavoritesView, FavoriteToggleView, SellerProfileView, StoreViewSet

router = DefaultRouter()
router.register("stores", StoreViewSet, basename="store")

urlpatterns = [
    path("sellers/<str:username>/", SellerProfileView.as_view(), name="seller-profile"),
    path("favorites/", FavoritesView.as_view(), name="favorites"),
    path("favorites/toggle/", FavoriteToggleView.as_view(), name="favorites-toggle"),
    path("", include(router.urls)),
]
