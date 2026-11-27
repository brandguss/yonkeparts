from django.contrib import admin

from .models import Category, Make, Part, PartImage


class PartImageInline(admin.TabularInline):
    model = PartImage
    extra = 0


@admin.register(Part)
class PartAdmin(admin.ModelAdmin):
    list_display = ("title", "seller", "store", "price", "stock", "status", "location_state", "created_at")
    list_filter = ("status", "condition", "category", "make", "location_state")
    search_fields = ("title", "part_number", "vehicle_model", "seller__username")
    inlines = [PartImageInline]
    raw_id_fields = ("seller", "store", "address")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "icon", "order")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Make)
class MakeAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


from .models import Bundle, BundleItem  # noqa: E402


class BundleItemInline(admin.TabularInline):
    model = BundleItem
    extra = 0
    raw_id_fields = ("part",)


@admin.register(Bundle)
class BundleAdmin(admin.ModelAdmin):
    list_display = ("title", "seller", "store", "price", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("title", "seller__username", "store__name")
    inlines = [BundleItemInline]
