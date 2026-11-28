from rest_framework import serializers

from apps.orders.models import Order, OrderItem

from .models import Report, Review


class ReviewSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(source="author.username", read_only=True)
    author_avatar = serializers.ImageField(source="author.avatar", read_only=True)
    is_mine = serializers.SerializerMethodField()
    part_title = serializers.CharField(source="part.title", read_only=True)

    class Meta:
        model = Review
        fields = [
            "id", "part", "part_title", "rating", "comment", "author_username", "author_avatar",
            "verified_purchase", "direct_deal", "is_mine", "created_at",
        ]
        read_only_fields = ["id", "verified_purchase", "direct_deal", "created_at"]

    def get_is_mine(self, obj):
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and obj.author_id == request.user.id)

    def validate(self, attrs):
        user = self.context["request"].user
        part = attrs.get("part", getattr(self.instance, "part", None))
        if self.instance is None:
            if part.seller_id == user.id:
                raise serializers.ValidationError("No puedes calificar tu propia pieza.")
            if Review.objects.filter(part=part, author=user).exists():
                raise serializers.ValidationError("Ya calificaste esta pieza; puedes editar tu calificación.")
        elif "part" in attrs and attrs["part"] != self.instance.part:
            raise serializers.ValidationError("No puedes cambiar la pieza de una calificación.")
        return attrs

    def create(self, validated_data):
        user = self.context["request"].user
        from django.db.models import Q

        part = validated_data["part"]
        # Compra verificada: la compró sola o dentro de un paquete
        validated_data["verified_purchase"] = OrderItem.objects.filter(
            Q(part=part) | Q(bundle__items__part=part), order__buyer=user, order__status__in=Order.PAID_STATUSES
        ).exists()
        if not validated_data["verified_purchase"]:
            from apps.orders.models import DirectSale

            # Venta por fuera registrada por el vendedor y confirmada por el comprador
            validated_data["direct_deal"] = DirectSale.objects.filter(
                Q(part=part) | Q(bundle__items__part=part), buyer=user, buyer_status=DirectSale.BuyerStatus.CONFIRMED,
                undone_at__isnull=True,
            ).exists()
        return Review.objects.create(author=user, **validated_data)


class ReportSerializer(serializers.ModelSerializer):
    reason_label = serializers.CharField(source="get_reason_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Report
        fields = [
            "id", "target_type", "part", "store", "reported_user", "review", "vehicle", "reason", "reason_label",
            "description", "status", "status_label", "resolution_note", "created_at",
        ]
        read_only_fields = ["id", "status", "resolution_note", "created_at"]

    def validate(self, attrs):
        target = attrs["target_type"]
        field = {"part": "part", "store": "store", "user": "reported_user", "review": "review", "vehicle": "vehicle"}[target]
        if not attrs.get(field):
            raise serializers.ValidationError({field: "Indica qué estás reportando."})
        user = self.context["request"].user
        if Report.objects.filter(
            reporter=user, target_type=target, status__in=["abierto", "en_revision"], **{field: attrs[field]}
        ).exists():
            raise serializers.ValidationError("Ya tienes un reporte abierto sobre esto. Lo estamos revisando.")
        return attrs


class AdminReportSerializer(ReportSerializer):
    reporter_username = serializers.CharField(source="reporter.username", read_only=True)
    target_label = serializers.SerializerMethodField()
    resolved_by_username = serializers.CharField(source="resolved_by.username", read_only=True, default=None)

    class Meta(ReportSerializer.Meta):
        fields = ReportSerializer.Meta.fields + [
            "reporter_username", "target_label", "resolution_action", "resolved_by_username", "resolved_at",
        ]

    def get_target_label(self, obj):
        if obj.part:
            return f"Pieza: {obj.part.title}"
        if obj.store:
            return f"Tienda: {obj.store.name}"
        if obj.reported_user:
            return f"Usuario: {obj.reported_user.username}"
        if obj.vehicle:
            return f"Auto: {obj.vehicle.title}"
        if obj.review:
            return f"Calificación de {obj.review.author.username}: “{obj.review.comment[:60]}”"
        return "Elemento eliminado"


class AdminReviewSerializer(ReviewSerializer):
    part_title = serializers.CharField(source="part.title", read_only=True)

    class Meta(ReviewSerializer.Meta):
        fields = ReviewSerializer.Meta.fields + ["is_visible", "part_title"]
        read_only_fields = ["id", "part", "rating", "comment", "verified_purchase", "direct_deal", "created_at"]
