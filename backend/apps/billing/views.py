"""Planes, suscripción, destacados e ingresos de la plataforma."""
from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Part
from apps.common.permissions import IsAdminRole
from apps.legal.services import require_current_consent

from . import services
from .models import Boost, Charge, Plan, Subscription
from .serializers import BoostSerializer, ChargeSerializer, PlanSerializer, SubscriptionSerializer


class PlanListView(APIView):
    """Planes públicos (página de precios para vendedores)."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        plans = Plan.objects.filter(is_active=True)
        return Response(
            {
                "plans": PlanSerializer(plans, many=True).data,
                "boost_price": settings.YP["BOOST_PRICE"],
                "boost_days": settings.YP["BOOST_DAYS"],
            }
        )


class MyPlanView(APIView):
    """Plan actual, suscripción, uso del mes y destacados del vendedor."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        try:
            sub = SubscriptionSerializer(user.subscription).data
        except Subscription.DoesNotExist:
            sub = None
        boosts = Boost.objects.filter(user=user, ends_at__gt=timezone.now()).select_related("part")
        return Response(
            {
                "plan": PlanSerializer(services.get_plan(user)).data,
                "subscription": sub,
                "usage": services.usage(user),
                "boosts": BoostSerializer(boosts, many=True).data,
                "charges": ChargeSerializer(Charge.objects.filter(user=user)[:20], many=True).data,
                "boost_price": settings.YP["BOOST_PRICE"],
                "boost_days": settings.YP["BOOST_DAYS"],
            }
        )


class SubscribeView(APIView):
    """POST {plan: "pro", token, card_last4}: cobra el mes con la pasarela y activa el plan."""

    permission_classes = [permissions.IsAuthenticated]
    throttle_scope = "payment"

    def post(self, request):
        require_current_consent(request.user)
        plan = get_object_or_404(Plan, code=request.data.get("plan"), is_active=True)
        try:
            sub = services.subscribe(
                request.user, plan, request.data.get("token", ""), str(request.data.get("card_last4", ""))
            )
        except services.BillingError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_402_PAYMENT_REQUIRED)
        from apps.notifications.models import Notification
        from apps.notifications.services import notify

        notify(
            request.user, Notification.Kind.PLAN, f"¡Bienvenido al plan {plan.name}!",
            f"Vigente hasta el {timezone.localtime(sub.current_period_end):%d/%m/%Y}. Comisión de {plan.commission_percent}% por venta.",
            link="/panel/plan", icon="fa-bolt",
        )
        return Response(SubscriptionSerializer(sub).data)


class CancelSubscriptionView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        try:
            sub = services.cancel_subscription(request.user)
        except services.BillingError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(SubscriptionSerializer(sub).data)


class BoostView(APIView):
    """POST {part, token?, card_last4?}: destaca una pieza (crédito del plan o pago)."""

    permission_classes = [permissions.IsAuthenticated]
    throttle_scope = "payment"

    def post(self, request):
        require_current_consent(request.user)
        part = get_object_or_404(Part, pk=request.data.get("part"))
        try:
            boost = services.boost_part(
                request.user, part, request.data.get("token", ""), str(request.data.get("card_last4", ""))
            )
        except services.BillingError as exc:
            return Response({"detail": exc.message}, status=status.HTTP_402_PAYMENT_REQUIRED)
        return Response(BoostSerializer(boost).data, status=status.HTTP_201_CREATED)


class RevenueView(APIView):
    """/api/panel/revenue/ — ingresos de la plataforma (solo admin)."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        from apps.orders.models import Order

        since = timezone.now() - timedelta(days=int(request.query_params.get("days", 30)))
        orders = Order.objects.filter(status__in=Order.PAID_STATUSES, paid_at__gte=since)
        charges = Charge.objects.filter(created_at__gte=since)
        by_kind = {row["kind"]: row["total"] for row in charges.values("kind").annotate(total=Sum("amount"))}
        commissions = orders.aggregate(total=Sum("commission_amount"), gmv=Sum("total"))
        from apps.orders.models import Payment

        fees = Payment.objects.filter(status="aprobado", paid_at__gte=since).aggregate(total=Sum("fee_total"))["total"] or 0
        active_subs = Subscription.objects.filter(current_period_end__gt=timezone.now()).exclude(status="vencida")
        return Response(
            {
                "gmv": commissions["gmv"] or 0,
                "commissions": commissions["total"] or 0,
                "protected_fees": fees,
                "subscriptions": by_kind.get(Charge.Kind.SUBSCRIPTION, 0),
                "boosts": by_kind.get(Charge.Kind.BOOST, 0),
                "ads": by_kind.get(Charge.Kind.AD, 0),
                "active_subscriptions": list(
                    active_subs.values("plan__name").annotate(total=Count("id")).order_by("plan__name")
                ),
                "mrr": active_subs.filter(status="activa").aggregate(total=Sum("plan__price_monthly"))["total"] or 0,
                "recent_charges": ChargeSerializer(Charge.objects.select_related("user")[:15], many=True).data,
            }
        )
