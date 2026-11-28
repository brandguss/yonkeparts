from rest_framework import serializers

from .models import AdCampaign, AdCity, AdFormat, week_label


def _abs(request, field):
    if not field:
        return None
    url = field.url
    return request.build_absolute_uri(url) if request and url.startswith("/") else url


class AdFormatSerializer(serializers.ModelSerializer):
    class Meta:
        model = AdFormat
        fields = [
            "code", "name", "description", "price_week", "price_launch", "price_growth", "prices",
            "slots_per_city", "max_per_seller", "min_width", "min_height",
        ]

    prices = serializers.SerializerMethodField()

    def get_prices(self, obj):
        return obj.prices()


class AdCitySerializer(serializers.ModelSerializer):
    class Meta:
        model = AdCity
        fields = ["id", "state", "city"]


class AdCityPricingSerializer(AdCitySerializer):
    """Ciudad con su nivel de precio y avance de tráfico (asistente de compra y admin)."""

    pricing = serializers.SerializerMethodField()

    class Meta(AdCitySerializer.Meta):
        fields = AdCitySerializer.Meta.fields + ["pricing"]

    def get_pricing(self, obj):
        from .pricing import city_pricing

        return city_pricing(obj)


class AdCampaignSerializer(serializers.ModelSerializer):
    format = AdFormatSerializer(read_only=True)
    city = AdCitySerializer(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    target_label = serializers.CharField(source="get_target_type_display", read_only=True)
    image = serializers.SerializerMethodField()
    weeks = serializers.SerializerMethodField()
    advertiser = serializers.CharField(read_only=True)
    seller_username = serializers.CharField(source="seller.username", read_only=True)
    report = serializers.SerializerMethodField()
    can_edit = serializers.SerializerMethodField()

    class Meta:
        model = AdCampaign
        fields = [
            "id", "format", "city", "title", "subtitle", "cta_text", "image", "target_type", "target_label", "target_id",
            "link_url", "status", "status_label", "reject_reason", "amount", "price_detail", "card_last4", "weeks",
            "first_week", "last_week", "advertiser", "seller_username", "report", "can_edit", "created_at", "refunded_at",
        ]

    def get_image(self, obj):
        return _abs(self.context.get("request"), obj.image)

    def get_weeks(self, obj):
        return [{"week_start": s.week_start.isoformat(), "label": week_label(s.week_start)} for s in obj.slots.all()]

    def get_report(self, obj):
        if obj.status not in (AdCampaign.Status.APPROVED, AdCampaign.Status.FINISHED):
            return None
        from .services import report

        return report(obj)

    def get_can_edit(self, obj):
        from django.utils import timezone

        return obj.status in (AdCampaign.Status.REVIEW, AdCampaign.Status.REJECTED) and obj.first_week > timezone.localdate()


def ad_as_banner(ad, request):
    """Anuncio pagado con la misma forma que un Banner, para el carrusel del inicio."""
    return {
        "id": f"ad-{ad.id}", "ad_id": ad.id, "title": ad.title, "subtitle": ad.subtitle, "image": _abs(request, ad.image),
        "cta_text": ad.cta_text, "link_url": ad.link_url, "advertiser": ad.advertiser,
    }
