"""API de «Busco esta pieza»."""
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import PartRequest, RequestResponse
from .serializers import BuyerRequestSerializer, SellerRequestSerializer


class MyRequestsView(APIView):
    """GET/POST /api/wanted/ — mis solicitudes (comprador)."""

    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        qs = PartRequest.objects.filter(buyer=request.user).select_related("make", "category", "buyer")
        return Response(BuyerRequestSerializer(qs[:50], many=True, context={"request": request}).data)

    def post(self, request):
        from apps.legal.services import require_current_consent

        require_current_consent(request.user)
        try:
            obj = services.create_request(request.user, request.data, request.FILES.get("image"))
        except services.WantedError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(BuyerRequestSerializer(obj, context={"request": request}).data, status=status.HTTP_201_CREATED)


class MyRequestDetailView(APIView):
    """GET /api/wanted/<id>/ · POST .../close/ {found} · POST .../choose/ {response}"""

    permission_classes = [permissions.IsAuthenticated]

    def _get(self, request, pk):
        return get_object_or_404(PartRequest.objects.select_related("make", "category", "buyer"), pk=pk, buyer=request.user)

    def get(self, request, pk):
        return Response(BuyerRequestSerializer(self._get(request, pk), context={"request": request}).data)

    def post(self, request, pk, action):
        obj = self._get(request, pk)
        try:
            if action == "close":
                services.close(obj, found=request.data.get("found") is True)
            elif action == "choose":
                response = get_object_or_404(RequestResponse, pk=request.data.get("response"), request=obj)
                services.choose(obj, response)
            else:
                return Response(status=404)
        except services.WantedError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(BuyerRequestSerializer(obj, context={"request": request}).data)


class InboxView(APIView):
    """GET /api/wanted/inbox/?scope=state|city&make=<slug>&vista=abiertas|respondidas — para vendedores."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        mine = Prefetch("responses", queryset=RequestResponse.objects.filter(seller=user))
        if request.query_params.get("vista") == "respondidas":
            qs = (PartRequest.objects.filter(responses__seller=user).select_related("make", "category", "buyer")
                  .prefetch_related(mine).distinct()[:100])
        else:
            qs = services.inbox(user, request.query_params.get("scope", "state"), request.query_params.get("make")).prefetch_related(mine)[:100]
        return Response({
            "results": SellerRequestSerializer(qs, many=True, context={"request": request}).data,
            "responses_left": services.responses_left(user),
            "free_limit": services.free_responses_limit(),
        })


class RespondView(APIView):
    """POST /api/wanted/<id>/respond/ {price, condition, message, part?, store?}"""

    permission_classes = [permissions.IsAuthenticated]
    throttle_scope = "lead"

    def post(self, request, pk):
        obj = get_object_or_404(PartRequest, pk=pk)
        try:
            services.respond(obj, request.user, request.data)
        except services.WantedError as exc:
            return Response({"detail": str(exc)}, status=400)
        obj = PartRequest.objects.prefetch_related(Prefetch("responses", queryset=RequestResponse.objects.filter(seller=request.user))).get(pk=pk)
        return Response(SellerRequestSerializer(obj, context={"request": request}).data, status=status.HTTP_201_CREATED)
