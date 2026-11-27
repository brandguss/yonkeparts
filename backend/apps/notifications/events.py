"""Eventos del negocio que generan notificaciones (compras, ventas, entregas, alertas, seguidores)."""
from django.conf import settings
from django.utils import timezone

from .models import Notification, SavedSearch
from .services import notify

K = Notification.Kind


def _items(order):
    return [{"title": i.title, "quantity": i.quantity, "total": i.line_total} for i in order.items.all()]


# ---------------------------------------------------------------------------
# Compras y ventas
# ---------------------------------------------------------------------------
def payment_approved(payment, orders):
    buyer = payment.buyer
    orders_ctx = [
        {
            "code": o.code,
            "seller": o.store.name if o.store else o.seller.username,
            "total": o.total,
            "items": _items(o),
            "pickup_address": o.pickup_address,
            "ticket_url": f"{settings.FRONTEND_URL}/ticket/{o.code}",
        }
        for o in orders
    ]
    first = orders[0]
    notify(
        buyer, K.PURCHASE, "¡Compra confirmada!",
        f"Pagaste ${payment.amount}. Te avisaremos cuando tu pieza esté lista para recoger.",
        link=f"/pedidos/{first.code}" if len(orders) == 1 else "/mis-compras",
        icon="fa-receipt",
        email={
            "template": "purchase", "subject": "Tu compra está confirmada", "pref": "email_purchases",
            "context": {"payment": payment, "orders": orders_ctx},
        },
    )
    for order in orders:
        notify(
            order.seller, K.SALE, f"¡Vendiste! Pedido {order.code}",
            f"{order.buyer.username} pagó ${order.total}. Alista la pieza y márcala como lista.",
            link=f"/panel/ventas/{order.code}", icon="fa-cash-register",
            email={
                "template": "sale", "subject": f"Nueva venta {order.code}", "pref": "email_sales",
                "context": {"order": order, "items": _items(order)},
            },
        )
        notify_store_team(order)


STATUS_COPY = {
    "alistando": ("Tu pieza se está alistando", "El vendedor ya está preparando tu pedido {code}.", "fa-screwdriver-wrench"),
    "lista": ("Tu pieza está lista para recoger", "Presenta tu QR o dicta tu código de entrega al recoger el pedido {code}.", "fa-qrcode"),
}


def order_advanced(order):
    from apps.orders.qr import qr_png_bytes

    title, body, icon = STATUS_COPY[order.status]
    context = {"order": order, "items": _items(order), "status": order.get_status_display()}
    inline = None
    if order.status == "lista":
        # El QR va incrustado en el correo (los clientes de correo bloquean imágenes base64)
        inline = {"qr": qr_png_bytes(order.pickup_url)}
        context.update({"pickup_code": f"{order.pickup_code[:3]} {order.pickup_code[3:]}", "has_qr": True})
    notify(
        order.buyer, K.PURCHASE, title, body.format(code=order.code), link=f"/pedidos/{order.code}", icon=icon,
        email={"template": "status", "subject": title, "pref": "email_purchases", "context": context, "inline_images": inline},
    )


def order_delivered(order):
    notify(
        order.buyer, K.PURCHASE, "Pedido entregado",
        f"Recibiste tu pedido {order.code}. ¿Qué tal la pieza? Califica al vendedor.",
        link=f"/pedidos/{order.code}", icon="fa-handshake",
        email={"template": "status", "subject": f"Entregamos tu pedido {order.code}", "pref": "email_purchases",
               "context": {"order": order, "items": _items(order), "status": "Entregado", "ask_review": True}},
    )
    notify(
        order.seller, K.SALE, f"Entrega confirmada · {order.code}",
        f"Venta cerrada. Recibes ${order.seller_payout} (comisión ${order.commission_amount}).",
        link=f"/panel/ventas/{order.code}", icon="fa-sack-dollar",
    )


def order_cancelled(order, by_user):
    for user, kind, link in (
        (order.buyer, K.PURCHASE, f"/pedidos/{order.code}"),
        (order.seller, K.SALE, f"/panel/ventas/{order.code}"),
    ):
        if user == by_user:
            continue
        pref = "email_purchases" if kind == K.PURCHASE else "email_sales"
        notify(
            user, kind, f"Pedido {order.code} cancelado",
            (order.cancel_reason or "El pedido fue cancelado.") + (" Se hizo el reembolso." if order.paid_at else ""),
            link=link, icon="fa-ban",
            email={"template": "generic", "subject": f"Pedido {order.code} cancelado", "pref": pref, "context": {}},
        )


# ---------------------------------------------------------------------------
# Piezas nuevas: alertas de búsqueda y seguidores
# ---------------------------------------------------------------------------
def part_published(part):
    """
    Revisa las alertas guardadas contra la pieza nueva. Para muchos usuarios conviene
    mover esto a una tarea en segundo plano.
    """
    from apps.catalog.filters import PartFilter
    from apps.catalog.models import Part
    from apps.stores.models import FavoriteSeller, FavoriteStore

    single = Part.objects.public().filter(pk=part.pk)
    if not single.exists():
        return
    link = f"/partes/{part.id}"
    alerted = set()
    for search in SavedSearch.objects.filter(is_active=True).exclude(user=part.seller).select_related("user"):
        if search.user_id in alerted or not PartFilter(search.params, queryset=single).qs.exists():
            continue
        alerted.add(search.user_id)
        search.matches_count += 1
        search.last_match_at = timezone.now()
        search.save(update_fields=["matches_count", "last_match_at"])
        notify(
            search.user, K.ALERT, f"Nueva pieza para tu alerta «{search.name}»",
            f"{part.title} · ${part.price} · {part.location_city or 'sin ubicación'}", link=link, icon="fa-bell",
            email={"template": "alert", "subject": f"Encontramos: {part.title}", "pref": "email_alerts" if search.notify_email else "_none",
                   "context": {"part": part, "search": search}},
        )

    # Seguidores de la tienda o del vendedor
    followers = set(FavoriteSeller.objects.filter(seller=part.seller).values_list("user_id", flat=True))
    if part.store_id:
        followers |= set(FavoriteStore.objects.filter(store_id=part.store_id).values_list("user_id", flat=True))
    from django.contrib.auth import get_user_model

    who = part.store.name if part.store else part.seller.username
    for user in get_user_model().objects.filter(pk__in=followers - alerted - {part.seller_id}, is_active=True):
        notify(
            user, K.FOLLOW, f"{who} publicó una pieza nueva", part.title, link=link, icon="fa-heart",
            email={"template": "alert", "subject": f"{who} publicó: {part.title}", "pref": "email_follows",
                   "context": {"part": part, "who": who}},
        )


def order_assigned(order, actor):
    notify(
        order.assigned_to, K.SALE, f"Te asignaron el pedido {order.code}",
        f"{actor.username} te asignó un pedido de {order.store.name if order.store else 'la tienda'}.",
        link=f"/panel/ventas/{order.code}", icon="fa-user-tag",
        email={"template": "generic", "subject": f"Te asignaron el pedido {order.code}", "pref": "email_sales", "context": {}},
    )


def notify_store_team(order):
    """Avisa al equipo con permiso de atender pedidos que entró un pedido nuevo (solo en la app)."""
    if not order.store_id:
        return
    from apps.team.models import StoreMember

    for member in StoreMember.objects.filter(store_id=order.store_id, status="activo", can_manage_orders=True).select_related("user"):
        notify(
            member.user, K.SALE, f"Nuevo pedido en {order.store.name}",
            f"Pedido {order.code} por ${order.total}. Tómalo desde el tablero de pedidos.",
            link="/panel/pedidos-tienda", icon="fa-clipboard-list",
        )
