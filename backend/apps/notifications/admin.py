from django.contrib import admin

from .models import Notification, NotificationPreference, SavedSearch


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("user", "kind", "title", "is_read", "created_at")
    list_filter = ("kind", "is_read")
    search_fields = ("user__username", "title")


@admin.register(SavedSearch)
class SavedSearchAdmin(admin.ModelAdmin):
    list_display = ("user", "name", "is_active", "notify_email", "matches_count", "created_at")


admin.site.register(NotificationPreference)
