"""Bandeja de notificaciones, preferencias de correo y alertas de búsqueda."""
from rest_framework import mixins, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification, NotificationPreference, SavedSearch
from .serializers import NotificationPreferenceSerializer, NotificationSerializer, SavedSearchSerializer


class NotificationViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """
    GET  /api/notifications/            bandeja (?unread=true, ?kind=venta)
    GET  /api/notifications/summary/    no leídas + últimas 8 (para la campana)
    POST /api/notifications/read/       {ids: [...]} o vacío para marcar todas
    """

    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["kind"]

    def get_queryset(self):
        qs = Notification.objects.filter(user=self.request.user)
        if self.request.query_params.get("unread") == "true":
            qs = qs.filter(is_read=False)
        return qs

    @action(detail=False, methods=["get"])
    def summary(self, request):
        qs = Notification.objects.filter(user=request.user)
        return Response(
            {
                "unread_count": qs.filter(is_read=False).count(),
                "latest": NotificationSerializer(qs[:8], many=True).data,
            }
        )

    @action(detail=False, methods=["post"])
    def read(self, request):
        qs = Notification.objects.filter(user=request.user, is_read=False)
        ids = request.data.get("ids")
        if ids:
            qs = qs.filter(pk__in=ids)
        updated = qs.update(is_read=True)
        return Response({"updated": updated})


class PreferencesView(APIView):
    """GET/PATCH /api/notifications/preferences/"""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(NotificationPreferenceSerializer(NotificationPreference.for_user(request.user)).data)

    def patch(self, request):
        prefs = NotificationPreference.for_user(request.user)
        serializer = NotificationPreferenceSerializer(prefs, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class SavedSearchViewSet(viewsets.ModelViewSet):
    """/api/alerts/ — mis alertas de búsqueda."""

    serializer_class = SavedSearchSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return SavedSearch.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
