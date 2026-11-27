"""Documentos legales, aceptación, privacidad del usuario y solicitudes ARCO."""
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsAdminRole

from . import services
from .models import ArcoRequest, Consent, LegalDocument
from .serializers import (
    AdminArcoRequestSerializer,
    ArcoRequestSerializer,
    ConsentSerializer,
    LegalDocumentSerializer,
    LegalDocumentSummarySerializer,
)


class LegalDocumentListView(APIView):
    """GET /api/legal/ — documentos vigentes (resumen)."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        docs = LegalDocument.objects.filter(is_current=True)
        return Response(LegalDocumentSummarySerializer(docs, many=True).data)


class LegalDocumentDetailView(APIView):
    """GET /api/legal/<kind>/ — versión vigente (o ?version=1.0 para una anterior)."""

    permission_classes = [permissions.AllowAny]

    def get(self, request, kind):
        version = request.query_params.get("version")
        lookup = {"kind": kind, "version": version} if version else {"kind": kind, "is_current": True}
        doc = get_object_or_404(LegalDocument, **lookup)
        data = LegalDocumentSerializer(doc).data
        data["versions"] = list(
            LegalDocument.objects.filter(kind=kind).values("version", "effective_date", "is_current")
        )
        return Response(data)


class AcceptView(APIView):
    """POST /api/legal/accept/ — acepta las versiones vigentes pendientes (re-aceptación)."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        if request.data.get("accept") is not True:
            return Response({"detail": "Debes marcar que aceptas los documentos."}, status=status.HTTP_400_BAD_REQUEST)
        pending = list(services.pending_documents(request.user))
        services.record_consents(request.user, request, pending, Consent.Method.UPDATE)
        return Response({"accepted": [str(d) for d in pending], "pending_legal": []})


class MyPrivacyView(APIView):
    """
    GET   /api/legal/me/   preferencias de privacidad + historial de consentimientos
    PATCH /api/legal/me/   {marketing_opt_in: bool}  (finalidades secundarias: se puede revocar)
    """

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        return Response(
            {
                "marketing_opt_in": user.marketing_opt_in,
                "consents": ConsentSerializer(user.consents.select_related("document"), many=True).data,
                "arco_requests": ArcoRequestSerializer(user.arco_requests.all(), many=True).data,
            }
        )

    def patch(self, request):
        user = request.user
        if "marketing_opt_in" in request.data:
            user.marketing_opt_in = bool(request.data["marketing_opt_in"])
            user.marketing_opt_in_at = timezone.now() if user.marketing_opt_in else None
            user.save(update_fields=["marketing_opt_in", "marketing_opt_in_at"])
        return self.get(request)


class ExportMyDataView(APIView):
    """GET /api/legal/my-data/ — descarga JSON con todos mis datos (derecho de acceso)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        response = JsonResponse(services.export_user_data(request.user), json_dumps_params={"ensure_ascii": False, "indent": 2})
        response["Content-Disposition"] = f'attachment; filename="mis-datos-yonkeparts-{request.user.pk}.json"'
        return response


class ArcoRequestViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    """
    POST /api/legal/arco/ — cualquier persona (con o sin cuenta) puede presentar una solicitud.
    GET  /api/legal/arco/ — mis solicitudes (requiere sesión).
    """

    serializer_class = ArcoRequestSerializer
    throttle_scope = "register"
    pagination_class = None

    def get_permissions(self):
        return [permissions.AllowAny()] if self.action == "create" else [permissions.IsAuthenticated()]

    def get_queryset(self):
        return ArcoRequest.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        user = self.request.user if self.request.user.is_authenticated else None
        serializer.save(user=user)


class AdminArcoViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """/api/panel/arco/ — bandeja de solicitudes ARCO (solo administradores)."""

    serializer_class = AdminArcoRequestSerializer
    permission_classes = [IsAdminRole]
    filterset_fields = ["status", "right"]
    search_fields = ["folio", "email", "full_name"]
    ordering = ["due_date"]

    def get_queryset(self):
        return ArcoRequest.objects.select_related("user", "resolved_by")

    @action(detail=True, methods=["post"])
    def respond(self, request, pk=None):
        """Body: {status: en_proceso|atendida|improcedente, response: "...", anonymize: bool}"""
        arco = self.get_object()
        new_status = request.data.get("status")
        if new_status not in ArcoRequest.Status.values:
            return Response({"detail": "Estado inválido."}, status=status.HTTP_400_BAD_REQUEST)
        text = str(request.data.get("response", "")).strip()
        if new_status in ("atendida", "improcedente") and not text:
            return Response({"detail": "Escribe la respuesta que recibirá la persona."}, status=status.HTTP_400_BAD_REQUEST)

        if request.data.get("anonymize") and arco.right == ArcoRequest.Right.CANCEL and arco.user:
            if arco.user.is_admin_role:
                return Response({"detail": "No se puede anonimizar una cuenta de administrador."}, status=400)
            services.anonymize_user(arco.user)
        if arco.right in (ArcoRequest.Right.OPPOSE, ArcoRequest.Right.REVOKE) and new_status == "atendida" and arco.user:
            arco.user.marketing_opt_in = False
            arco.user.save(update_fields=["marketing_opt_in"])

        arco.status = new_status
        arco.response = text
        if new_status in ("atendida", "improcedente"):
            arco.resolved_by = request.user
            arco.resolved_at = timezone.now()
        arco.save()
        if arco.user and arco.user.is_active and new_status != "recibida":
            from apps.notifications.models import Notification
            from apps.notifications.services import notify

            notify(
                arco.user, Notification.Kind.ACCOUNT, f"Tu solicitud {arco.folio}: {arco.get_status_display()}",
                text[:300], link="/panel/perfil#privacidad", icon="fa-user-shield",
                email={"template": "generic", "subject": f"Solicitud {arco.folio}", "pref": None, "context": {}},
            )
        return Response(self.get_serializer(arco).data)
