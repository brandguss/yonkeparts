from django.contrib import admin

from .models import Boost, Charge, Plan, Subscription


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("name", "price_monthly", "commission_percent", "max_active_parts", "max_stores", "monthly_boosts", "is_active")
    list_editable = ("price_monthly", "commission_percent", "is_active")


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("user", "plan", "status", "current_period_end")
    list_filter = ("plan", "status")
    search_fields = ("user__username",)


@admin.register(Boost)
class BoostAdmin(admin.ModelAdmin):
    list_display = ("part", "user", "source", "starts_at", "ends_at")
    list_filter = ("source",)
    raw_id_fields = ("part",)


@admin.register(Charge)
class ChargeAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "kind", "description", "amount")
    list_filter = ("kind",)
