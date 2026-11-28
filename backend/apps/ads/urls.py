from django.urls import path

from . import views

urlpatterns = [
    path("ads/options/", views.AdOptionsView.as_view()),
    path("ads/availability/", views.AdAvailabilityView.as_view()),
    path("ads/quote/", views.AdQuoteView.as_view()),
    path("ads/campaigns/", views.AdCampaignListView.as_view()),
    path("ads/campaigns/<int:pk>/", views.AdCampaignDetailView.as_view()),
    path("ads/campaigns/<int:pk>/cancel/", views.AdCancelView.as_view()),
    path("ads/<int:pk>/click/", views.AdClickView.as_view()),
    path("ads/impressions/", views.AdImpressionView.as_view()),
    path("panel/ads/", views.PanelAdListView.as_view()),
    path("panel/ads/<int:pk>/review/", views.PanelAdReviewView.as_view()),
    path("panel/ads/calendar/", views.PanelAdCalendarView.as_view()),
    path("panel/ads/cities/<int:pk>/tier/", views.PanelAdCityTierView.as_view()),
]
