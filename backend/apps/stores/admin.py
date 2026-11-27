from django.contrib import admin

from .models import Store


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "is_verified", "is_official", "is_active", "created_at")
    list_filter = ("is_verified", "is_official", "is_active")
    search_fields = ("name", "owner__username")
    prepopulated_fields = {"slug": ("name",)}
