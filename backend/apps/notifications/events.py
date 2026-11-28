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
        buyer, K.PURCHASE, "Pagado · tu compra está confirmada",
        f"Pagaste ${payment.amount}. Te avisaremos cuando el vendedor empiece a alistar tu pieza.",
        link=f"/pedidos/{first.code}" if len(orders) == 1 else "/mis-compras",
        icon="fa-receipt",
        email={
            "template": "purchase", "subject": "Tu compra está confirmada", "pref": "email_purchases",
            "context": {"payment": payment, "orders": orders_ctx},
        },
    )
    for order in orders:
        notify(
            order.seller, K.SALE, f"Pagado · ¡vendiste! Pedido {order.code}",
            f"{order.buyer.username} pagó ${order.total}. Alista la pieza y márcala como lista.",
            link=f"/panel/ventas/{order.code}", icon="fa-cash-register",
            email={
                "template": "sale", "subject": f"Nueva venta {order.code}", "pref": "email_sales",
                "context": {"order": order, "items": _items(order)},
            },
        )
        notify_store_team(order)


STATUS_COPY = {
    "alistando": ("Alistando · tu pieza se está preparando", "El vendedor ya está preparando tu pedido {code}.", "fa-screwdriver-wrench"),
    "lista": ("Lista · ya puedes recoger tu pieza", "Presenta tu QR o dicta tu código de entrega al recoger el pedido {code}.", "fa-qrcode"),
}
SELLER_STATUS = {"alistando": "Alistando", "lista": "Lista para recoger", "entregada": "Entregada"}


def _notify_store_side(order, actor, status):
    """Si un empleado movió el pedido, avisa al dueño (y al encargado asignado si no fue él)."""
    if actor is None:
        return
    label = SELLER_STATUS[status]
    targets = {order.seller}
    if order.assigned_to_id:
        targets.add(order.assigned_to)
    for user in targets - {actor}:
        notify(
            user, K.SALE, f"{label} · pedido {order.code}", f"{actor.username} marcó el pedido como «{label.lower()}».",
            link=f"/panel/ventas/{order.code}", icon="fa-clipboard-check",
        )


def order_advanced(order, actor=None):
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
    _notify_store_side(order, actor, order.status)


def order_delivered(order, actor=None):
    notify(
        order.buyer, K.PURCHASE, "Entregada · ¿qué tal tu pieza?",
        f"Recibiste tu pedido {order.code}. Califica al vendedor y deja tu reseña.",
        link=f"/pedidos/{order.code}?calificar=1", icon="fa-star",
        email={"template": "status", "subject": f"Entregamos tu pedido {order.code}", "pref": "email_purchases",
               "context": {"order": order, "items": _items(order), "status": "Entregado", "ask_review": True}},
    )
    receives = f"Recibes ${order.seller_payout}." if not order.commission_amount else f"Recibes ${order.seller_payout} (comisión ${order.commission_amount})."
    notify(
        order.seller, K.SALE, f"Entregada · pedido {order.code}", f"Venta cerrada. {receives}",
        link=f"/panel/ventas/{order.code}", icon="fa-sack-dollar",
    )
    if order.assigned_to_id and order.assigned_to_id not in (order.seller_id, getattr(actor, "id", None)):
        notify(order.assigned_to, K.SALE, f"Entregada · pedido {order.code}", "Pedido cerrado. ¡Buen trabajo!",
               link=f"/panel/ventas/{order.code}", icon="fa-sack-dollar")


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
            link="/panel/pedidos?vista=tiendas", icon="fa-clipboard-list",
        )


# ---------------------------------------------------------------------------
# Ventas por fuera e inventario al día
# ---------------------------------------------------------------------------
def direct_sale_to_confirm(sale):
    seller_name = sale.store.name if sale.store else sale.seller.username
    notify(
        sale.buyer, K.PURCHASE, f"¿Compraste «{sale.title}»?",
        f"{seller_name} registró que te vendió {sale.quantity} pieza(s) por trato directo. Confírmalo para poder calificar.",
        link=f"/mis-compras?confirmar={sale.id}", icon="fa-handshake",
    )


def direct_sale_answered(sale):
    ok = sale.buyer_status == "confirmada"
    notify(
        sale.seller, K.SALE,
        f"{sale.buyer.username} {'confirmó' if ok else 'no reconoce'} la compra de «{sale.title}»",
        "Ya puede dejarte una calificación." if ok else "Revisa el registro: si te equivocaste de comprador, puedes deshacerlo en las primeras 48 horas.",
        link="/panel/ventas-directas", icon="fa-handshake" if ok else "fa-circle-question",
    )


def ask_if_sold(part, contacts):
    notify(
        part.seller, K.SALE, f"¿Ya vendiste «{part.title}»?",
        f"Tuvo {contacts} contacto(s) por WhatsApp o teléfono. Si se vendió, regístralo para que nadie pregunte por una pieza que ya no tienes.",
        link=f"/panel/piezas?revisar={part.id}", icon="fa-circle-question",
    )


def ask_if_available(part):
    notify(
        part.seller, K.SALE, f"¿Sigue disponible «{part.title}»?",
        "Lleva un mes sin cambios. Confírmalo con un clic; si no respondes en 7 días la pausaremos para que no reciba preguntas de más.",
        link=f"/panel/piezas?revisar={part.id}", icon="fa-clock-rotate-left",
    )


def part_auto_paused(part):
    notify(
        part.seller, K.SALE, f"Pausamos «{part.title}»",
        "No confirmaste si seguía disponible. No se borró: reactívala con «Sigue disponible».",
        link=f"/panel/piezas?revisar={part.id}", icon="fa-pause",
    )


# ---------------------------------------------------------------------------
# Publicidad de vendedores
# ---------------------------------------------------------------------------
def ad_submitted(campaign, resubmitted=False):
    from apps.accounts.models import User

    notify(
        campaign.seller, K.PLAN, "Tu anuncio está en revisión" if not resubmitted else "Recibimos tu anuncio corregido",
        f"«{campaign.title}» ({campaign.format.name}, {campaign.city}). Te avisamos en cuanto lo revisemos, normalmente en menos de 24 horas.",
        link="/panel/anuncios", icon="fa-bullhorn",
    )
    for admin in User.objects.filter(role="admin", is_active=True):
        notify(admin, K.ACCOUNT, "Anuncio por revisar", f"{campaign.advertiser}: «{campaign.title}» ({campaign.format.name}, {campaign.city}).",
               link="/admin/anuncios", icon="fa-bullhorn")


def ad_reviewed(campaign):
    if campaign.status == "aprobado":
        notify(
            campaign.seller, K.PLAN, f"¡Aprobado! «{campaign.title}»",
            f"Tu anuncio sale desde la semana del {campaign.first_week:%d/%m} en {campaign.city}.",
            link="/panel/anuncios", icon="fa-circle-check",
            email={"template": "generic", "subject": "Tu anuncio fue aprobado", "pref": "email_sales", "context": {}},
        )
    else:
        notify(
            campaign.seller, K.PLAN, f"Corrige tu anuncio «{campaign.title}»",
            f"Motivo: {campaign.reject_reason} Corrígelo antes del {campaign.first_week:%d/%m}; si no, te reembolsamos completo.",
            link="/panel/anuncios", icon="fa-pen-to-square",
            email={"template": "generic", "subject": "Tu anuncio necesita cambios", "pref": "email_sales", "context": {}},
        )


def ad_cancelled(campaign, reason):
    notify(
        campaign.seller, K.PLAN, f"Reembolsamos tu anuncio «{campaign.title}»",
        f"{reason} Te devolvimos ${campaign.amount} a tu tarjeta.", link="/panel/anuncios", icon="fa-rotate-left",
    )


def ad_finished(campaign, data):
    notify(
        campaign.seller, K.PLAN, f"Resultados de «{campaign.title}»",
        f"{data['impressions']} vistas, {data['clicks']} clics y {data['contacts']} contactos a tu tienda en esas semanas.",
        link="/panel/anuncios", icon="fa-chart-column",
    )


def _money(value):
    return f"${float(value):,.0f}"


def ad_price_rising(city, sellers):
    """La ciudad ya tiene el tráfico del siguiente nivel: se avisa 7 días antes de subir el precio."""
    from apps.accounts.models import User
    from apps.ads.models import AdFormat

    prices = " y ".join(
        f"{f.name.lower()} {_money(f.price_for(city.price_tier))} → {_money(f.price_for(city.pending_tier))}"
        for f in AdFormat.objects.filter(is_active=True)
    )
    when = f"{city.pending_from:%d/%m}"
    for seller in sellers:
        notify(
            seller, K.PLAN, f"La publicidad en {city.city} sube el {when}",
            f"El inicio ya tiene {city.weekly_visitors:,} visitas por semana. Nuevo precio por semana: {prices}. "
            f"Lo que apartes antes del {when} conserva el precio actual en todas sus semanas.",
            link="/panel/anunciarme", icon="fa-arrow-trend-up",
            email={"template": "generic", "subject": f"La publicidad en {city.city} sube el {when}", "pref": "email_sales", "context": {}},
        )
    for admin in User.objects.filter(role="admin", is_active=True):
        notify(admin, K.ACCOUNT, f"{city.city}: el precio de la publicidad sube el {when}",
               f"{city.weekly_visitors:,} visitas por semana. Pasa a {city.get_pending_tier_display().lower()}. Se avisó a {len(sellers)} anunciante(s).",
               link="/admin/anuncios", icon="fa-arrow-trend-up")


def ad_price_changed(city, direction):
    from apps.accounts.models import User

    for admin in User.objects.filter(role="admin", is_active=True):
        notify(
            admin, K.ACCOUNT, f"{city.city}: {city.get_price_tier_display().lower()}",
            ("Ya aplica el precio nuevo de la publicidad." if direction == "up"
             else f"El tráfico bajó a {city.weekly_visitors:,} visitas por semana; el precio de la publicidad bajó."),
            link="/admin/anuncios", icon="fa-arrow-trend-up" if direction == "up" else "fa-arrow-trend-down",
        )
