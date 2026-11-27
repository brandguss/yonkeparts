"""Gestión de equipos: invitar, dar de alta/baja, privilegios, invitaciones y métricas."""
from datetime import timedelta

from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.stores.models import Store

from . import services
from .models import StoreMember
from .serializers import PERMISSION_FIELDS, InvitationSerializer, InviteSerializer, MemberSerializer

K = Notification.Kind
OPEN = ["pagado", "alistando", "lista"]


def with_metrics(qs):
    """Agrega pedidos abiertos y completados (asignados a cada miembro en su tienda)."""
    month_start = timezone.localtime().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    same_store = Q(user__assigned_orders__store=F("store"))
    return qs.annotate(
        open_orders=Count("user__assigned_orders", filter=same_store & Q(user__assigned_orders__status__in=OPEN), distinct=True),
        completed_month=Count(
            "user__assigned_orders",
            filter=same_store & Q(user__assigned_orders__status="entregada", user__assigned_orders__delivered_at__gte=month_start),
            distinct=True,
        ),
        completed_total=Count("user__assigned_orders", filter=same_store & Q(user__assigned_orders__status="entregada"), distinct=True),
    )


def owned_store(request, slug):
    store = get_object_or_404(Store, slug=slug)
    if not (request.user.is_admin_role or store.owner_id == request.user.id):
        raise PermissionDenied("Solo el dueño de la tienda puede administrar su equipo.")
    return store


class StoreTeamView(APIView):
    """
    GET  /api/team/stores/<slug>/members/   equipo de la tienda con métricas (dueño)
    POST /api/team/stores/<slug>/members/   invitar {login, title, permisos...}
    """

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, slug):
        store = owned_store(request, slug)
        members = with_metrics(store.members.select_related("user", "store").exclude(status=StoreMember.Status.DECLINED))
        from apps.billing.services import get_plan

        return Response(
            {
                "members": MemberSerializer(members, many=True, context={"request": request}).data,
                "seats_used": services.staff_seats_used(store.owner),
                "seats_max": get_plan(store.owner).max_staff,
                "permissions": StoreMember.PERMISSIONS,
            }
        )

    def post(self, request, slug):
        from apps.legal.services import require_current_consent

        require_current_consent(request.user)
        store = owned_store(request, slug)
        serializer = InviteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        user = data.pop("login")
        if user.id == store.owner_id:
            return Response({"detail": "Eres el dueño: ya tienes todos los permisos."}, status=400)
        if not services.can_add_staff(store.owner, user):
            from apps.billing.services import get_plan

            plan = get_plan(store.owner)
            return Response(
                {"detail": f"Tu plan {plan.name} permite {plan.max_staff} persona(s) en tu equipo. Mejora tu plan para sumar más."},
                status=400,
            )
        member, created = StoreMember.objects.get_or_create(store=store, user=user, defaults={**data, "invited_by": request.user})
        if not created:
            if member.status == StoreMember.Status.ACTIVE:
                return Response({"detail": f"{user.username} ya es parte del equipo de {store.name}."}, status=400)
            for key, value in data.items():
                setattr(member, key, value)
            member.status = StoreMember.Status.INVITED
            member.invited_by = request.user
            member.save()
        notify(
            user, K.ACCOUNT, f"{store.name} te invitó a su equipo",
            f"Puesto: {member.title}. Acepta la invitación para empezar a atender pedidos.",
            link="/panel/trabajo", icon="fa-people-group",
            email={"template": "generic", "subject": f"Invitación al equipo de {store.name}", "pref": None, "context": {}},
        )
        return Response(MemberSerializer(member, context={"request": request}).data, status=status.HTTP_201_CREATED)


class MemberDetailView(APIView):
    """PATCH /api/team/members/<id>/ (puesto, champion, permisos, alta/baja) · DELETE cancela invitación."""

    permission_classes = [permissions.IsAuthenticated]

    def _member(self, request, pk):
        member = get_object_or_404(StoreMember.objects.select_related("store", "user"), pk=pk)
        owned_store(request, member.store.slug)
        return member

    def patch(self, request, pk):
        member = self._member(request, pk)
        before_status = member.status
        before_perms = member.permissions
        serializer = MemberSerializer(member, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data.get("status")
        if new_status == StoreMember.Status.ACTIVE and before_status == StoreMember.Status.INACTIVE:
            if not services.can_add_staff(member.store.owner, member.user):
                return Response({"detail": "Tu plan no tiene lugares disponibles en el equipo."}, status=400)
        member = serializer.save()
        store = member.store

        if new_status and new_status != before_status:
            if new_status == StoreMember.Status.INACTIVE:
                member.left_at = timezone.now()
                member.save(update_fields=["left_at"])
                # Sus pedidos abiertos regresan a "sin asignar"
                store.orders.filter(assigned_to=member.user, status__in=OPEN).update(assigned_to=None, assigned_at=None)
                notify(member.user, K.ACCOUNT, f"Ya no formas parte del equipo de {store.name}", "El dueño te dio de baja.", link="/panel/trabajo", icon="fa-user-minus")
            else:
                member.left_at = None
                member.save(update_fields=["left_at"])
                notify(member.user, K.ACCOUNT, f"Te reactivaron en {store.name}", "Ya puedes volver a atender pedidos.", link="/panel/trabajo", icon="fa-user-check")
        elif member.permissions != before_perms and member.status == StoreMember.Status.ACTIVE:
            notify(member.user, K.ACCOUNT, f"Cambiaron tus permisos en {store.name}", "Revisa lo que ahora puedes hacer.", link="/panel/trabajo", icon="fa-user-shield")
        return Response(MemberSerializer(member, context={"request": request}).data)

    def delete(self, request, pk):
        member = self._member(request, pk)
        if member.status not in (StoreMember.Status.INVITED, StoreMember.Status.DECLINED):
            return Response({"detail": "Para quitar a alguien activo, dale de baja (se conserva su historial)."}, status=400)
        member.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyWorkView(APIView):
    """GET /api/team/my-work/ — mis invitaciones pendientes y tiendas donde trabajo (con mis métricas)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = with_metrics(
            StoreMember.objects.filter(user=request.user).select_related("store", "store__owner", "invited_by")
        ).exclude(status=StoreMember.Status.DECLINED)
        data = InvitationSerializer(qs, many=True, context={"request": request}).data
        return Response(
            {
                "invitations": [m for m in data if m["status"] == StoreMember.Status.INVITED],
                "stores": [m for m in data if m["status"] == StoreMember.Status.ACTIVE],
                "former": [m for m in data if m["status"] == StoreMember.Status.INACTIVE],
            }
        )


class RespondInvitationView(APIView):
    """POST /api/team/invitations/<id>/respond/ {accept: true|false}"""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        member = get_object_or_404(StoreMember.objects.select_related("store"), pk=pk, user=request.user, status=StoreMember.Status.INVITED)
        accept = request.data.get("accept") is True
        if accept:
            from apps.legal.services import require_current_consent

            require_current_consent(request.user)
        member.status = StoreMember.Status.ACTIVE if accept else StoreMember.Status.DECLINED
        member.joined_at = timezone.now() if accept else None
        member.save(update_fields=["status", "joined_at", "updated_at"])
        notify(
            member.store.owner, K.ACCOUNT,
            f"{request.user.username} {'aceptó' if accept else 'rechazó'} unirse a {member.store.name}",
            f"Puesto: {member.title}", link="/panel/equipo", icon="fa-people-group",
        )
        return Response(InvitationSerializer(member).data)


class LeaveStoreView(APIView):
    """POST /api/team/memberships/<id>/leave/ — el empleado sale del equipo."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        member = get_object_or_404(StoreMember.objects.select_related("store"), pk=pk, user=request.user, status=StoreMember.Status.ACTIVE)
        member.status = StoreMember.Status.INACTIVE
        member.left_at = timezone.now()
        member.save(update_fields=["status", "left_at", "updated_at"])
        member.store.orders.filter(assigned_to=request.user, status__in=OPEN).update(assigned_to=None, assigned_at=None)
        notify(member.store.owner, K.ACCOUNT, f"{request.user.username} salió del equipo de {member.store.name}", "Sus pedidos abiertos quedaron sin asignar.", link="/panel/equipo", icon="fa-user-minus")
        return Response({"detail": "Saliste del equipo."})


class TeamDashboardView(APIView):
    """
    GET /api/team/stores/<slug>/dashboard/?days=30
    Carga de trabajo para dueño o quien puede asignar; finanzas solo para dueño o con privilegio.
    """

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, slug):
        store = get_object_or_404(Store, slug=slug)
        user = request.user
        can_finance = services.store_perm(user, store, "can_view_finances")
        can_see_team = services.store_perm(user, store, "can_assign_orders") or can_finance
        if not services.store_perm(user, store, "can_manage_orders") and not can_finance:
            raise PermissionDenied("No tienes acceso a este tablero.")

        since = timezone.now() - timedelta(days=int(request.query_params.get("days", 30)))
        orders = store.orders.exclude(status="pendiente_pago").exclude(status="cancelada", paid_at__isnull=True)
        by_status = dict(orders.values_list("status").annotate(c=Count("id")))
        data = {
            "store": {"name": store.name, "slug": store.slug},
            "by_status": {s: by_status.get(s, 0) for s in ["pagado", "alistando", "lista", "entregada", "cancelada"]},
            "unassigned": orders.filter(status__in=OPEN, assigned_to__isnull=True).count(),
            "mine_open": orders.filter(status__in=OPEN, assigned_to=user).count(),
            "permissions": {
                "finances": can_finance,
                "team": can_see_team,
                "assign": services.store_perm(user, store, "can_assign_orders"),
                "is_owner": store.owner_id == user.id or user.is_admin_role,
            },
        }
        if can_see_team:
            members = with_metrics(store.members.filter(status=StoreMember.Status.ACTIVE).select_related("user", "store"))
            data["team"] = [
                {"username": m.user.username, "name": m.user.first_name or m.user.username, "avatar": m.user.avatar.url if m.user.avatar else None,
                 "title": m.title, "open": m.open_orders, "completed_month": m.completed_month, "completed_total": m.completed_total}
                for m in members
            ]
        if can_finance:
            paid = orders.filter(status__in=["pagado", "alistando", "lista", "entregada"], paid_at__gte=since)
            totals = paid.aggregate(sales=Sum("total"), commission=Sum("commission_amount"), payout=Sum("seller_payout"), count=Count("id"))
            data["finances"] = {k: v or 0 for k, v in totals.items()}
        return Response(data)
