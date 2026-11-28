from django.contrib import admin

from .models import PartRequest, RequestResponse


class ResponseInline(admin.TabularInline):
    model = RequestResponse
    extra = 0
    readonly_fields = ("seller", "store", "price", "condition", "message", "created_at")


@admin.register(PartRequest)
class PartRequestAdmin(admin.ModelAdmin):
    list_display = ("title", "buyer", "city", "state", "status", "notified_sellers", "created_at")
    list_filter = ("status", "state")
    search_fields = ("title", "buyer__username", "vehicle_model")
    inlines = [ResponseInline]
