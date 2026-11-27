from django.urls import path

from . import views

urlpatterns = [
    path("leads/", views.RecordLeadView.as_view(), name="lead-record"),
    path("leads/stats/", views.LeadStatsView.as_view(), name="lead-stats"),
]
