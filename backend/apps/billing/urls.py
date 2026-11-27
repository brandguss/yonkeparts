from django.urls import path

from . import views

urlpatterns = [
    path("plans/", views.PlanListView.as_view(), name="plans"),
    path("billing/me/", views.MyPlanView.as_view(), name="billing-me"),
    path("billing/subscribe/", views.SubscribeView.as_view(), name="billing-subscribe"),
    path("billing/cancel/", views.CancelSubscriptionView.as_view(), name="billing-cancel"),
    path("billing/boosts/", views.BoostView.as_view(), name="billing-boost"),
]
