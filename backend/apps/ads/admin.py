from django.contrib import admin

from .models import AdCampaign, AdCity, AdFormat, AdSlot, CityVisit


@admin.register(AdFormat)
class AdFormatAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "price_launch", "price_growth", "price_week", "slots_per_city", "max_per_seller", "is_active")
    list_editable = ("price_launch", "price_growth", "price_week", "slots_per_city", "max_per_seller", "is_active")


@admin.register(AdCity)
class AdCityAdmin(admin.ModelAdmin):
    list_display = ("city", "state", "is_open", "price_tier", "tier_locked", "weekly_visitors", "pending_tier", "pending_from")
    list_editable = ("is_open",)
    readonly_fields = ("weekly_visitors", "traffic_days", "traffic_updated_at", "pending_tier", "pending_from", "tier_since")


@admin.register(CityVisit)
class CityVisitAdmin(admin.ModelAdmin):
    list_display = ("city", "day")
    list_filter = ("city",)
    date_hierarchy = "day"


class AdSlotInline(admin.TabularInline):
    model = AdSlot
    extra = 0
    readonly_fields = ("week_start", "format", "city")


@admin.register(AdCampaign)
class AdCampaignAdmin(admin.ModelAdmin):
    list_display = ("title", "seller", "format", "city", "status", "first_week", "last_week", "amount", "impressions", "clicks")
    list_filter = ("status", "format", "city")
    search_fields = ("title", "seller__username", "store__name")
    inlines = [AdSlotInline]
