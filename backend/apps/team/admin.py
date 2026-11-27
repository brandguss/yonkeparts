from django.contrib import admin

from .models import StoreMember


@admin.register(StoreMember)
class StoreMemberAdmin(admin.ModelAdmin):
    list_display = ("user", "store", "title", "status", "is_champion", "can_manage_orders", "can_view_finances", "joined_at")
    list_filter = ("status", "is_champion")
    search_fields = ("user__username", "store__name")
