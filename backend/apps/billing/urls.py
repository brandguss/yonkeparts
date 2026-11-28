from django.urls import path

from . import views

urlpatterns = [
    path("plans/", views.PlanListView.as_view(), name="plans"),
    path("billing/me/", views.MyPlanView.as_view(), name="billing-me"),
    path("billing/subscribe/", views.SubscribeView.as_view(), name="billing-subscribe"),
    path("billing/cancel/", views.CancelSubscriptionView.as_view(), name="billing-cancel"),
    path("billing/boosts/", views.BoostView.as_view(), name="billing-boost"),
    path("billing/fiscal/", views.FiscalProfileView.as_view(), name="billing-fiscal"),
    path("billing/charges/<int:pk>/invoice/", views.ChargeInvoiceView.as_view(), name="billing-invoice"),
    path("billing/invoices/<int:pk>/<str:kind>/", views.InvoiceFileView.as_view(), name="billing-invoice-file"),
]
