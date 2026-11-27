from rest_framework import serializers

from .models import Notification, NotificationPreference, SavedSearch

# Filtros que se pueden guardar en una alerta (los mismos del catálogo)
ALLOWED_PARAMS = {"q", "category", "make", "model", "year", "condition", "state", "city", "price_min", "price_max", "store", "on_offer"}


class NotificationSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = Notification
        fields = ["id", "kind", "kind_label", "title", "body", "link", "icon", "is_read", "created_at"]


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationPreference
        fields = ["email_purchases", "email_sales", "email_alerts", "email_monthly", "email_follows"]


class SavedSearchSerializer(serializers.ModelSerializer):
    class Meta:
        model = SavedSearch
        fields = ["id", "name", "params", "notify_email", "is_active", "matches_count", "last_match_at", "created_at"]
        read_only_fields = ["id", "matches_count", "last_match_at", "created_at"]

    def validate_params(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("Filtros inválidos.")
        clean = {k: str(v)[:80] for k, v in value.items() if k in ALLOWED_PARAMS and v not in ("", None)}
        if not clean:
            raise serializers.ValidationError("Elige al menos un filtro (pieza, marca, modelo, año…) para crear la alerta.")
        return clean

    def validate(self, attrs):
        user = self.context["request"].user
        if self.instance is None and user.saved_searches.count() >= 20:
            raise serializers.ValidationError("Puedes tener máximo 20 alertas.")
        return attrs
