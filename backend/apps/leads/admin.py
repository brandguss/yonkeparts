from django.contrib import admin

from .models import LeadEvent


@admin.register(LeadEvent)
class LeadEventAdmin(admin.ModelAdmin):
    list_display = ("kind", "seller", "part", "store", "vehicle", "created_at")
    list_filter = ("kind",)
    search_fields = ("seller__username", "part__title", "store__name")
    readonly_fields = [f.name for f in LeadEvent._meta.fields]
