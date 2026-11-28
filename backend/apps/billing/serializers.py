from rest_framework import serializers

from .models import Boost, Charge, FiscalProfile, Plan, Subscription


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
    invoice = serializers.SerializerMethodField()
    can_invoice = serializers.SerializerMethodField()

    class Meta:
        model = Charge
        fields = ["id", "kind", "kind_label", "description", "amount", "card_last4", "username", "created_at", "invoice", "can_invoice"]

    def get_invoice(self, obj):
        inv = getattr(obj, "invoice", None)
        if not inv:
            return None
        return {"id": inv.id, "status": inv.status, "status_label": inv.get_status_display(), "uuid": inv.uuid, "error": inv.error}

    def get_can_invoice(self, obj):
        from .invoicing import can_request

        return can_request(obj)[0]


class FiscalProfileSerializer(serializers.ModelSerializer):
    regime_label = serializers.CharField(source="get_tax_regime_display", read_only=True)

    class Meta:
        model = FiscalProfile
        fields = ["rfc", "legal_name", "tax_regime", "regime_label", "zip_code", "cfdi_use", "email", "auto_invoice"]
