from django.contrib import admin

from .models import Banner, Offer


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = ("title", "is_active", "order", "starts_at", "ends_at")
    list_filter = ("is_active",)


@admin.register(Offer)
class OfferAdmin(admin.ModelAdmin):
    list_display = ("part", "discount_percent", "is_featured", "is_active", "starts_at", "ends_at")
    list_filter = ("is_active", "is_featured")
    raw_id_fields = ("part",)
