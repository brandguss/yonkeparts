from django.contrib import admin

from .models import Vehicle, VehicleImage, VehicleListing


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ("owner", "make", "model", "year", "is_primary")
    search_fields = ("owner__username", "model")


class VehicleImageInline(admin.TabularInline):
    model = VehicleImage
    extra = 0


@admin.register(VehicleListing)
class VehicleListingAdmin(admin.ModelAdmin):
    list_display = ("__str__", "seller", "condition", "price", "status", "location_city", "created_at")
    list_filter = ("status", "condition", "documents", "make")
    search_fields = ("model", "seller__username")
    inlines = [VehicleImageInline]
