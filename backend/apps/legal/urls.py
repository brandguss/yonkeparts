from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("arco", views.ArcoRequestViewSet, basename="arco")

urlpatterns = [
    path("legal/", views.LegalDocumentListView.as_view(), name="legal-list"),
    path("legal/accept/", views.AcceptView.as_view(), name="legal-accept"),
    path("legal/me/", views.MyPrivacyView.as_view(), name="legal-me"),
    path("legal/my-data/", views.ExportMyDataView.as_view(), name="legal-my-data"),
    path("legal/", include(router.urls)),
    path("legal/<str:kind>/", views.LegalDocumentDetailView.as_view(), name="legal-detail"),
]
