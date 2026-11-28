from django.contrib import admin

from .models import CartItem, Order, OrderEvent, OrderItem, Payment


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("part", "title", "unit_price", "discount_percent", "final_unit_price", "quantity", "line_total")


class OrderEventInline(admin.TabularInline):
    model = OrderEvent
    extra = 0
    readonly_fields = ("status", "note", "created_by", "created_at")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("code", "buyer", "seller", "status", "total", "created_at")
    list_filter = ("status",)
    search_fields = ("code", "buyer__username", "seller__username")
    inlines = [OrderItemInline, OrderEventInline]
    readonly_fields = ("checkout_id", "pickup_token")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("checkout_id", "buyer", "amount", "status", "provider", "card_last4", "created_at")
    list_filter = ("status", "provider")


admin.site.register(CartItem)


from .models import DirectSale  # noqa: E402


@admin.register(DirectSale)
class DirectSaleAdmin(admin.ModelAdmin):
    list_display = ("title", "seller", "store", "quantity", "unit_price", "buyer", "buyer_status", "created_at", "undone_at")
    list_filter = ("buyer_status",)
    search_fields = ("title", "seller__username", "buyer__username")
    readonly_fields = ("stock_moves", "created_at", "undone_at", "buyer_responded_at")
