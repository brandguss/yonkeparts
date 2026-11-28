from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("orders", views.OrderViewSet, basename="order")
router.register("direct-sales", views.DirectSaleViewSet, basename="direct-sale")

urlpatterns = [
    path("cart/", views.CartView.as_view(), name="cart"),
    path("cart/items/<int:pk>/", views.CartItemView.as_view(), name="cart-item"),
    path("checkout/", views.CheckoutView.as_view(), name="checkout"),
    path("checkout/<uuid:checkout_id>/", views.CheckoutDetailView.as_view(), name="checkout-detail"),
    path("checkout/<uuid:checkout_id>/pay/", views.PayView.as_view(), name="checkout-pay"),
    path("", include(router.urls)),
]
