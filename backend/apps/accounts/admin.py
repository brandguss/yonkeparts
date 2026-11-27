from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Address, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "email", "role", "is_verified", "is_active", "date_joined")
    list_filter = ("role", "is_verified", "is_active")
    search_fields = ("username", "email", "first_name", "last_name")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("YonkeParts", {"fields": ("role", "is_verified", "phone", "avatar", "google_sub")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("YonkeParts", {"fields": ("email", "role")}),
    )


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ("label", "user", "city", "state", "postal_code")
    search_fields = ("user__username", "city", "neighborhood")
    list_filter = ("state",)
