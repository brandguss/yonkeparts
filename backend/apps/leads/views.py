"""Registro de contactos y estadísticas para el vendedor."""
from datetime import timedelta

from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import LeadEvent

K = LeadEvent.Kind


class RecordLeadView(APIView):
    """POST /api/leads/ {kind, part | store | vehicle} — lo llama el frontend al hacer clic en contactar."""

    permission_classes = [permissions.AllowAny]
    throttle_scope = "lead"

    def post(self, request):
        from apps.catalog.models import Part
        from apps.stores.models import Store
        from apps.vehicles.models import VehicleListing

        kind = request.data.get("kind")
        if kind not in K.values:
            return Response({"detail": "Tipo de contacto inválido."}, status=400)
        part = store = vehicle = bundle = None
        if request.data.get("bundle"):
            from apps.catalog.models import Bundle

            bundle = get_object_or_404(Bundle.objects.select_related("store", "seller"), pk=request.data["bundle"])
            seller, store = bundle.seller, bundle.store
        elif request.data.get("part"):
            part = get_object_or_404(Part.objects.select_related("store", "seller"), pk=request.data["part"])
            seller, store = part.seller, part.store
        elif request.data.get("store"):
            store = get_object_or_404(Store.objects.select_related("owner"), slug=request.data["store"])
            seller = store.owner
        elif request.data.get("vehicle"):
            vehicle = get_object_or_404(VehicleListing.objects.select_related("seller", "store"), pk=request.data["vehicle"])
            seller, store = vehicle.seller, vehicle.store
        else:
            return Response({"detail": "Indica la pieza, tienda o auto."}, status=400)
        event = services.record(request, kind, seller=seller, part=part, store=store, vehicle=vehicle, bundle=bundle)
        return Response({"recorded": event is not None}, status=201 if event else 200)


class LeadStatsView(APIView):
    """
    GET /api/leads/stats/?days=30&store=<slug>
    Gratis: totales. Pro y Yonke: además serie diaria, piezas con más contactos y desglose por tienda.
    """

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from apps.billing.services import get_plan
        from apps.stores.models import Store
        from apps.team.services import store_perm

        user = request.user
        days = max(1, min(int(request.query_params.get("days", 30)), 365))
        since = timezone.now() - timedelta(days=days)
        slug = request.query_params.get("store")
        if slug:
            store = get_object_or_404(Store, slug=slug)
            if not store_perm(user, store, "can_view_finances"):
                raise PermissionDenied("Solo el dueño o quien tiene el privilegio de ver ganancias puede ver estas estadísticas.")
            qs = LeadEvent.objects.filter(store=store)
            plan = get_plan(store.owner)
            sales_filter = {"store": store}
        else:
            qs = LeadEvent.objects.filter(seller=user)
            plan = get_plan(user)
            sales_filter = {"seller": user}
        qs = qs.filter(created_at__gte=since)

        # Ventas del periodo: por fuera (registradas por el vendedor) y con Pago protegido
        from apps.orders.models import DirectSale, Order

        direct = DirectSale.objects.filter(created_at__gte=since, undone_at__isnull=True, **sales_filter).count()
        online = Order.objects.filter(paid_at__gte=since, status__in=["pagado", "alistando", "lista", "entregada"], **sales_filter).count()

        totals = {k: 0 for k in K.values}
        totals.update(dict(qs.values_list("kind").annotate(c=Count("id"))))
        contacts = sum(totals[k] for k in LeadEvent.CONTACT_KINDS)
        data = {
            "days": days,
            "totals": totals,
            "contacts": contacts,
            "contact_rate": round(contacts * 100 / totals["vista"], 1) if totals["vista"] else 0,
            "sales": {"direct": direct, "online": online, "total": direct + online},
            "sale_rate": round((direct + online) * 100 / contacts, 1) if contacts else 0,
            "full": plan.has_stats,
            "plan": plan.name,
        }
        if plan.has_stats:
            contact_q = Q(kind__in=LeadEvent.CONTACT_KINDS)
            daily = (
                qs.annotate(day=TruncDate("created_at"))
                .values("day")
                .annotate(views=Count("id", filter=Q(kind=K.VIEW)), contacts=Count("id", filter=contact_q))
                .order_by("day")
            )
            data["daily"] = [{"day": d["day"].isoformat(), "views": d["views"], "contacts": d["contacts"]} for d in daily]
            data["top_parts"] = list(
                qs.filter(part__isnull=False)
                .values("part_id", "part__title")
                .annotate(views=Count("id", filter=Q(kind=K.VIEW)), contacts=Count("id", filter=contact_q))
                .order_by("-contacts", "-views")[:10]
            )
            if not slug:
                data["by_store"] = list(
                    qs.values("store__name", "store__slug")
                    .annotate(views=Count("id", filter=Q(kind=K.VIEW)), contacts=Count("id", filter=contact_q))
                    .order_by("-contacts")
                )
        return Response(data)
