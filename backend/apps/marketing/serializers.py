from rest_framework import serializers

from apps.catalog.models import Part

from .models import Banner, Offer


class BannerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Banner
        fields = [
            "id", "title", "subtitle", "image", "cta_text", "link_url", "is_active", "order",
            "starts_at", "ends_at", "advertiser", "state", "city", "impressions", "clicks", "created_at",
        ]
        read_only_fields = ["id", "impressions", "clicks", "created_at"]


class OfferSerializer(serializers.ModelSerializer):
    part = serializers.PrimaryKeyRelatedField(queryset=Part.objects.all())
    part_title = serializers.CharField(source="part.title", read_only=True)
    part_price = serializers.DecimalField(source="part.price", max_digits=10, decimal_places=2, read_only=True)
    seller_username = serializers.CharField(source="part.seller.username", read_only=True)
    is_current = serializers.SerializerMethodField()

    class Meta:
        model = Offer
        fields = [
            "id", "part", "part_title", "part_price", "seller_username", "title", "discount_percent",
            "starts_at", "ends_at", "is_active", "is_featured", "is_current", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def get_is_current(self, obj):
        return Offer.objects.active().filter(pk=obj.pk).exists()

    def validate_part(self, part):
        user = self.context["request"].user
        if not user.is_admin_role and part.seller_id != user.id:
            raise serializers.ValidationError("Solo puedes crear ofertas de tus propias piezas.")
        return part

    def validate(self, attrs):
        user = self.context["request"].user
        # Solo el admin decide qué aparece destacado en el home
        if not user.is_admin_role:
            attrs.pop("is_featured", None)
        starts = attrs.get("starts_at", getattr(self.instance, "starts_at", None))
        ends = attrs.get("ends_at", getattr(self.instance, "ends_at", None))
        if starts and ends and ends <= starts:
            raise serializers.ValidationError({"ends_at": "La fecha final debe ser posterior al inicio."})
        return attrs
