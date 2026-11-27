from django.contrib import admin

from .models import Report, Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("part", "author", "rating", "verified_purchase", "is_visible", "created_at")
    list_filter = ("rating", "is_visible", "verified_purchase")
    search_fields = ("part__title", "author__username", "comment")


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("id", "target_type", "reason", "reporter", "status", "created_at")
    list_filter = ("status", "reason", "target_type")
