from rest_framework import serializers

from .models import ArcoRequest, Consent, LegalDocument
from .services import render_content


class LegalDocumentSummarySerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = LegalDocument
        fields = ["id", "kind", "kind_label", "version", "title", "summary", "effective_date"]


class LegalDocumentSerializer(LegalDocumentSummarySerializer):
    content = serializers.SerializerMethodField()

    class Meta(LegalDocumentSummarySerializer.Meta):
        fields = LegalDocumentSummarySerializer.Meta.fields + ["content"]

    def get_content(self, obj):
        return render_content(obj.content)


class ConsentSerializer(serializers.ModelSerializer):
    document = LegalDocumentSummarySerializer(read_only=True)
    method_label = serializers.CharField(source="get_method_display", read_only=True)

    class Meta:
        model = Consent
        fields = ["id", "document", "method", "method_label", "accepted_at", "ip_address"]


class ArcoRequestSerializer(serializers.ModelSerializer):
    right_label = serializers.CharField(source="get_right_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = ArcoRequest
        fields = [
            "id", "folio", "full_name", "email", "right", "right_label", "description", "status",
            "status_label", "response", "due_date", "resolved_at", "created_at",
        ]
        read_only_fields = ["id", "folio", "status", "response", "due_date", "resolved_at", "created_at"]

    def validate_description(self, value):
        if len(value.strip()) < 15:
            raise serializers.ValidationError("Describe tu solicitud con un poco más de detalle.")
        return value


class AdminArcoRequestSerializer(ArcoRequestSerializer):
    username = serializers.CharField(source="user.username", read_only=True, default=None)
    resolved_by_username = serializers.CharField(source="resolved_by.username", read_only=True, default=None)
    is_overdue = serializers.SerializerMethodField()

    class Meta(ArcoRequestSerializer.Meta):
        fields = ArcoRequestSerializer.Meta.fields + ["username", "resolved_by_username", "is_overdue"]

    def get_is_overdue(self, obj):
        from django.utils import timezone

        return obj.status in ("recibida", "en_proceso") and obj.due_date < timezone.localdate()
