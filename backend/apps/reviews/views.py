"""Calificaciones públicas, reportes de usuarios y moderación del admin."""
from django.utils import timezone
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.catalog.models import Part
from apps.common.permissions import IsModeratorOrAdmin, IsOwnerOrAdmin

from .models import Report, Review
from .serializers import AdminReportSerializer, AdminReviewSerializer, ReportSerializer, ReviewSerializer


class ReviewViewSet(viewsets.ModelViewSet):
    """/api/reviews/?part=<id> — listar; POST calificar; PATCH/DELETE la mía."""

    serializer_class = ReviewSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsOwnerOrAdmin]
    owner_field = "author"
    filterset_fields = ["part", "rating"]

    def get_queryset(self):
        qs = Review.objects.select_related("author", "part")
        # ?store=<slug> o ?seller=<username> para las reseñas de un perfil
        store = self.request.query_params.get("store")
        seller = self.request.query_params.get("seller")
        if store:
            qs = qs.filter(part__store__slug=store)
        if seller:
            qs = qs.filter(part__seller__username__iexact=seller)
        if self.action in ("list", "retrieve"):
            return qs.filter(is_visible=True)
        return qs


class ReportViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    """/api/reports/ — crear reporte y ver los míos."""

    serializer_class = ReportSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Report.objects.filter(reporter=self.request.user)

    def perform_create(self, serializer):
        serializer.save(reporter=self.request.user)


class AdminReportViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """/api/panel/reports/ — bandeja de reportes y resolución."""

    serializer_class = AdminReportSerializer
    permission_classes = [IsModeratorOrAdmin]
    filterset_fields = ["status", "reason", "target_type"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return Report.objects.select_related("reporter", "part", "store", "reported_user", "review__author", "vehicle__make")

    ACTIONS = ["none", "pause_part", "restore_part", "hide_review", "deactivate_store", "suspend_user", "pause_vehicle", "restore_vehicle"]

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        """
        Body: {status: resuelto|descartado|en_revision, action: none|pause_part|restore_part|hide_review|
               deactivate_store|suspend_user|pause_vehicle|restore_vehicle, note: "..."}
        """
        report = self.get_object()
        new_status = request.data.get("status", Report.Status.RESOLVED)
        sanction = request.data.get("action", "none")
        if new_status not in Report.Status.values or sanction not in self.ACTIONS:
            return Response({"detail": "Estado o acción inválida."}, status=status.HTTP_400_BAD_REQUEST)
        if sanction == "suspend_user" and not request.user.is_admin_role:
            return Response({"detail": "Solo un administrador puede suspender usuarios."}, status=403)

        # La pausa por moderación queda marcada: el vendedor no puede reactivar la pieza o el auto por su cuenta
        if sanction == "pause_part" and report.part:
            Part.objects.filter(pk=report.part_id).update(status=Part.Status.PAUSED, moderation_paused=True)
        elif sanction == "restore_part" and report.part:
            Part.objects.filter(pk=report.part_id).update(status=Part.Status.ACTIVE, moderation_paused=False)
        elif sanction == "restore_vehicle" and report.vehicle:
            report.vehicle.moderation_paused = False
            report.vehicle.status = "activa"
            report.vehicle.save(update_fields=["status", "moderation_paused", "updated_at"])
        elif sanction == "hide_review" and report.review:
            Review.objects.filter(pk=report.review_id).update(is_visible=False)
        elif sanction == "pause_vehicle" and report.vehicle:
            report.vehicle.status = "pausada"
            report.vehicle.moderation_paused = True
            report.vehicle.save(update_fields=["status", "moderation_paused", "updated_at"])
        elif sanction == "deactivate_store" and report.store:
            report.store.is_active = False
            report.store.save(update_fields=["is_active", "updated_at"])
        elif sanction == "suspend_user":
            target = (
                report.reported_user
                or (report.part and report.part.seller)
                or (report.vehicle and report.vehicle.seller)
                or (report.store and report.store.owner)
            )
            if target and not target.is_admin_role:
                target.is_active = False
                target.save(update_fields=["is_active"])

        report.status = new_status
        report.resolution_action = sanction
        report.resolution_note = str(request.data.get("note", ""))[:300]
        if new_status in (Report.Status.RESOLVED, Report.Status.DISMISSED):
            report.resolved_by = request.user
            report.resolved_at = timezone.now()
        report.save()
        return Response(self.get_serializer(report).data)


class AdminReviewViewSet(
    mixins.ListModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet
):
    """/api/panel/reviews/ — ocultar/mostrar o borrar calificaciones."""

    serializer_class = AdminReviewSerializer
    permission_classes = [IsModeratorOrAdmin]
    filterset_fields = ["is_visible", "rating"]
    search_fields = ["comment", "author__username", "part__title"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return Review.objects.select_related("author", "part")

    def update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return super().update(request, *args, **kwargs)
