"""
Carrito, pedidos y pagos.

Flujo de un pedido (quién lo dispara):
  pendiente_pago  -> checkout creado, esperando pago             (comprador)
  pagado          -> pasarela aprueba el cargo; ticket disponible (automático)
  alistando       -> el vendedor empieza a preparar la pieza      (vendedor)
  lista           -> pieza lista; se genera el QR de recolección  (vendedor)
  entregada       -> el vendedor escanea el QR del comprador      (vendedor + QR)
  cancelada       -> cancelación con reembolso simulado y regreso de stock
"""
import uuid

from django.conf import settings
from django.utils import timezone
from django.db import models

from apps.common.models import TimeStampedModel


class CartItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart_items")
    # Una pieza suelta o un paquete (exactamente uno de los dos)
    part = models.ForeignKey("catalog.Part", on_delete=models.CASCADE, related_name="+", null=True, blank=True)
    bundle = models.ForeignKey("catalog.Bundle", on_delete=models.CASCADE, related_name="+", null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "artículo en carrito"
        verbose_name_plural = "carritos"
        ordering = ["-added_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "part"], name="unique_cart_part"),
            models.UniqueConstraint(fields=["user", "bundle"], name="unique_cart_bundle"),
        ]

    @property
    def product(self):
        return self.part or self.bundle

    @property
    def unit_price(self):
        return self.part.final_price if self.part_id else self.bundle.price

    @property
    def max_quantity(self):
        return self.part.stock if self.part_id else self.bundle.available_quantity


class Order(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pendiente_pago", "Pendiente de pago"
        PAID = "pagado", "Pagado"
        PREPARING = "alistando", "Alistando pieza"
        READY = "lista", "Lista para recoger"
        DELIVERED = "entregada", "Entregada"
        CANCELLED = "cancelada", "Cancelada"

    # Estados que cuentan como venta pagada
    PAID_STATUSES = ["pagado", "alistando", "lista", "entregada"]

    code = models.CharField("folio", max_length=16, unique=True)
    checkout_id = models.UUIDField(db_index=True)
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="purchases")
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="sales")
    store = models.ForeignKey("stores.Store", on_delete=models.SET_NULL, null=True, blank=True, related_name="orders")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    pickup_address = models.TextField("dónde recoger", blank=True)
    pickup_token = models.CharField(max_length=64, blank=True)
    # Código numérico alterno al QR (para quien no puede escanear)
    pickup_code = models.CharField("código de entrega", max_length=8, blank=True)
    failed_pickup_attempts = models.PositiveSmallIntegerField(default=0)
    # Monetización: comisión de la plataforma según el plan del vendedor
    commission_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    commission_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    seller_payout = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    paid_at = models.DateTimeField(null=True, blank=True)
    preparing_at = models.DateTimeField(null=True, blank=True)
    ready_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=200, blank=True)
    # Equipo: quién atiende el pedido dentro de la tienda
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_orders"
    )
    assigned_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "pedido"
        verbose_name_plural = "pedidos"
        ordering = ["-created_at"]

    def __str__(self):
        return self.code

    @property
    def pickup_url(self):
        """URL que va dentro del QR: el vendedor la abre al escanear y confirma la entrega."""
        return f"{settings.FRONTEND_URL}/panel/entregar/{self.code}?t={self.pickup_token}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    part = models.ForeignKey("catalog.Part", on_delete=models.SET_NULL, null=True, blank=True, related_name="order_items")
    # Copia de los datos al momento de comprar (por si la pieza cambia o se borra)
    title = models.CharField(max_length=150)
    image_path = models.CharField(max_length=300, blank=True)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    discount_percent = models.PositiveSmallIntegerField(default=0)
    final_unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)
    line_total = models.DecimalField(max_digits=12, decimal_places=2)
    # Paquete: piezas que incluye al momento de comprar [{"part": id, "quantity": n, "title": "..."}]
    bundle = models.ForeignKey("catalog.Bundle", on_delete=models.SET_NULL, null=True, blank=True, related_name="order_items")
    components = models.JSONField(default=list, blank=True)

    class Meta:
        verbose_name = "artículo de pedido"
        verbose_name_plural = "artículos de pedido"


class OrderEvent(models.Model):
    """Historial del pedido (línea de tiempo que ve el comprador)."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="events")
    status = models.CharField(max_length=20, choices=Order.Status.choices)
    note = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class Payment(TimeStampedModel):
    """Un pago cubre todos los pedidos de un checkout (pueden ser varios vendedores)."""

    class Status(models.TextChoices):
        PENDING = "pendiente", "Pendiente"
        APPROVED = "aprobado", "Aprobado"
        DECLINED = "rechazado", "Rechazado"
        REFUNDED = "reembolsado", "Reembolsado"

    checkout_id = models.UUIDField(unique=True, default=uuid.uuid4)
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    # Tarifa de Pago protegido que paga el comprador (incluida en amount). Es el ingreso de YonkeParts.
    fee_total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.PENDING)
    provider = models.CharField(max_length=30, default="mock")
    provider_reference = models.CharField(max_length=100, blank=True)
    card_brand = models.CharField(max_length=20, blank=True)
    card_last4 = models.CharField(max_length=4, blank=True)
    holder_name = models.CharField(max_length=120, blank=True)
    failure_reason = models.CharField(max_length=200, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "pago"
        verbose_name_plural = "pagos"
        ordering = ["-created_at"]


class DirectSale(models.Model):
    """
    Venta cerrada por fuera de la app (WhatsApp, teléfono, en el local).
    No mueve dinero: solo descuenta inventario y, si el comprador lo confirma, le permite calificar.
    """

    class BuyerStatus(models.TextChoices):
        NONE = "sin_comprador", "Sin comprador indicado"
        PENDING = "pendiente", "Esperando confirmación"
        CONFIRMED = "confirmada", "Confirmada por el comprador"
        REJECTED = "rechazada", "El comprador no la reconoce"

    UNDO_HOURS = 48

    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="direct_sales")
    store = models.ForeignKey("stores.Store", on_delete=models.SET_NULL, null=True, blank=True, related_name="direct_sales")
    part = models.ForeignKey("catalog.Part", on_delete=models.SET_NULL, null=True, blank=True, related_name="direct_sales")
    bundle = models.ForeignKey("catalog.Bundle", on_delete=models.SET_NULL, null=True, blank=True, related_name="direct_sales")
    title = models.CharField(max_length=160)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField("precio de venta", max_digits=10, decimal_places=2, null=True, blank=True)
    # Lo que se descontó del inventario, para poder deshacerlo: [{"part": id, "quantity": n}]
    stock_moves = models.JSONField(default=list, blank=True)
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="direct_purchases")
    buyer_status = models.CharField(max_length=15, choices=BuyerStatus.choices, default=BuyerStatus.NONE)
    buyer_responded_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField("nota", max_length=200, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    undone_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "venta por fuera"
        verbose_name_plural = "ventas por fuera"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.quantity} × {self.title}"

    @property
    def total(self):
        return (self.unit_price or 0) * self.quantity

    @property
    def can_undo(self):
        from datetime import timedelta

        return self.undone_at is None and timezone.now() - self.created_at < timedelta(hours=self.UNDO_HOURS)
