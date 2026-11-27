from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import NotificationViewSet, PreferencesView, SavedSearchViewSet

router = DefaultRouter()
router.register("notifications", NotificationViewSet, basename="notification")
router.register("alerts", SavedSearchViewSet, basename="alert")

urlpatterns = [
    path("notifications/preferences/", PreferencesView.as_view(), name="notification-preferences"),
    path("", include(router.urls)),
]
