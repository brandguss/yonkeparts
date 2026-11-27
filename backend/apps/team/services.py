"""Reglas de permisos de equipo, reutilizadas por pedidos, piezas y tableros."""
from django.db.models import Q

from .models import StoreMember


def membership(user, store):
    if not (user and user.is_authenticated and store):
        return None
    return StoreMember.objects.filter(user=user, store=store, status=StoreMember.Status.ACTIVE).first()


def store_perm(user, store, perm):
    """¿El usuario tiene el privilegio `perm` en la tienda? Dueño y admin: siempre."""
    if not (user and user.is_authenticated and store):
        return False
    if user.is_admin_role or store.owner_id == user.id:
        return True
    member = membership(user, store)
    return bool(member and getattr(member, perm, False))


def stores_with_perm(user, perm):
    """IDs de tiendas donde el usuario es dueño o miembro activo con ese privilegio."""
    from apps.stores.models import Store

    if not user.is_authenticated:
        return Store.objects.none().values("id")
    return Store.objects.filter(
        Q(owner=user) | Q(members__user=user, members__status=StoreMember.Status.ACTIVE, **{f"members__{perm}": True})
    ).values("id")


def staff_seats_used(owner):
    """Personas distintas (activas o invitadas) en todas las tiendas del dueño."""
    return (
        StoreMember.objects.filter(store__owner=owner, status__in=[StoreMember.Status.ACTIVE, StoreMember.Status.INVITED])
        .values("user")
        .distinct()
        .count()
    )


def can_add_staff(owner, user_to_add):
    from apps.billing.services import get_plan

    if owner.is_admin_role:
        return True
    already = StoreMember.objects.filter(
        store__owner=owner, user=user_to_add, status__in=[StoreMember.Status.ACTIVE, StoreMember.Status.INVITED]
    ).exists()
    return already or staff_seats_used(owner) < get_plan(owner).max_staff


def order_assignees(order):
    """Usuarios que pueden recibir el pedido: el dueño y miembros activos con permiso de atender pedidos."""
    from django.contrib.auth import get_user_model

    User = get_user_model()
    if not order.store_id:
        return User.objects.filter(pk=order.seller_id)
    member_ids = StoreMember.objects.filter(
        store_id=order.store_id, status=StoreMember.Status.ACTIVE, can_manage_orders=True
    ).values("user")
    return User.objects.filter(Q(pk=order.seller_id) | Q(pk__in=member_ids), is_active=True)
