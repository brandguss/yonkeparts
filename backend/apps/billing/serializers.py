from rest_framework import serializers

from .models import Boost, Charge, Plan, Subscription


class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = [
            "id", "code", "name", "tagline", "price_monthly", "commission_percent", "max_active_parts",
            "max_stores", "monthly_boosts", "max_vehicle_listings", "max_staff", "can_bulk_import", "has_badge", "has_stats",
        ]


class SubscriptionSerializer(serializers.ModelSerializer):
    plan = PlanSerializer(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    is_current = serializers.BooleanField(read_only=True)

    class Meta:
        model = Subscription
        fields = ["plan", "status", "status_label", "is_current", "current_period_start", "current_period_end"]


class BoostSerializer(serializers.ModelSerializer):
    part_title = serializers.CharField(source="part.title", read_only=True)
    source_label = serializers.CharField(source="get_source_display", read_only=True)

    class Meta:
        model = Boost
        fields = ["id", "part", "part_title", "source", "source_label", "starts_at", "ends_at", "created_at"]


class ChargeSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    username = serializers.CharField(source="user.username", read_only=True, default=None)

    class Meta:
        model = Charge
        fields = ["id", "kind", "kind_label", "description", "amount", "card_last4", "username", "created_at"]
