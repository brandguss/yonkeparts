"""Vistas de autenticación, perfil y direcciones."""
from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.models import update_last_login
from django.db import IntegrityError
from django.db.models import Q
from rest_framework import generics, permissions, status, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Address
from .serializers import (
    AddressSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    RegisterSerializer,
    UserSerializer,
    tokens_for,
)

User = get_user_model()


def _auth_response(user, request, status_code=status.HTTP_200_OK):
    """Respuesta estándar de login/registro: usuario + tokens."""
    return Response(
        {"user": UserSerializer(user, context={"request": request}).data, "tokens": tokens_for(user)},
        status=status_code,
    )


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_scope = "register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = serializer.save()
            # Constancia de aceptación: versión, fecha, IP y navegador
            from apps.legal.models import Consent
            from apps.legal.services import current_required_documents, record_consents

            record_consents(user, request, current_required_documents(), Consent.Method.SIGNUP)
        except IntegrityError:
            # Carrera entre dos registros simultáneos con el mismo usuario/correo
            return Response(
                {"detail": "El usuario o correo ya existe."}, status=status.HTTP_400_BAD_REQUEST
            )
        return _auth_response(user, request, status.HTTP_201_CREATED)


class LoginView(APIView):
    """Login con usuario O correo + contraseña."""

    permission_classes = [permissions.AllowAny]
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        login = serializer.validated_data["login"].strip()
        password = serializer.validated_data["password"]

        candidate = User.objects.filter(Q(username__iexact=login) | Q(email__iexact=login)).first()
        if candidate is None:
            # Ejecuta un hash igualmente para no revelar por tiempo de respuesta si existe
            User().set_password(password)
            return Response(
                {"detail": "Usuario/correo o contraseña incorrectos."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not candidate.is_active and candidate.check_password(password):
            return Response(
                {"detail": "Tu cuenta está suspendida. Contacta a soporte."},
                status=status.HTTP_403_FORBIDDEN,
            )

        user = authenticate(request, username=candidate.username, password=password)
        if user is None:
            return Response(
                {"detail": "Usuario/correo o contraseña incorrectos."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        update_last_login(None, user)
        return _auth_response(user, request)


class LogoutView(APIView):
    """Invalida el refresh token (blacklist)."""

    def post(self, request):
        token = request.data.get("refresh")
        if token:
            try:
                RefreshToken(token).blacklist()
            except TokenError:
                pass
        return Response(status=status.HTTP_205_RESET_CONTENT)


class GoogleLoginView(APIView):
    """
    Login con Google Identity Services.
    El frontend envía el `credential` (ID token) que entrega el botón de Google.
    Queda inactivo (501) hasta configurar GOOGLE_OAUTH_CLIENT_ID.
    """

    permission_classes = [permissions.AllowAny]
    throttle_scope = "login"

    def post(self, request):
        client_id = settings.GOOGLE_OAUTH_CLIENT_ID
        if not client_id:
            return Response(
                {"detail": "El inicio de sesión con Google aún no está configurado."},
                status=status.HTTP_501_NOT_IMPLEMENTED,
            )
        credential = request.data.get("credential")
        if not credential:
            return Response({"detail": "Falta el token de Google."}, status=status.HTTP_400_BAD_REQUEST)

        # Import aquí para no requerir la librería si Google no se usa
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token

        try:
            info = id_token.verify_oauth2_token(credential, google_requests.Request(), client_id)
        except ValueError:
            return Response({"detail": "Token de Google inválido."}, status=status.HTTP_401_UNAUTHORIZED)

        if not info.get("email_verified"):
            return Response(
                {"detail": "Tu correo de Google no está verificado."}, status=status.HTTP_401_UNAUTHORIZED
            )

        sub = info["sub"]
        email = info["email"].lower()
        user = User.objects.filter(google_sub=sub).first()
        if user is None:
            user = User.objects.filter(email__iexact=email).first()
            if user:
                # Vincula la cuenta existente con Google
                user.google_sub = sub
                user.save(update_fields=["google_sub"])
            else:
                user = User(
                    username=self._unique_username(email.split("@")[0]),
                    email=email,
                    first_name=info.get("given_name", "")[:150],
                    last_name=info.get("family_name", "")[:150],
                    google_sub=sub,
                )
                user.set_unusable_password()
                user.save()

        if not user.is_active:
            return Response({"detail": "Tu cuenta está suspendida."}, status=status.HTTP_403_FORBIDDEN)
        update_last_login(None, user)
        return _auth_response(user, request)

    @staticmethod
    def _unique_username(base):
        base = "".join(c for c in base if c.isalnum() or c in "._")[:24] or "usuario"
        candidate, i = base, 1
        while User.objects.filter(username__iexact=candidate).exists():
            i += 1
            candidate = f"{base}{i}"
        return candidate


class MeView(generics.RetrieveUpdateAPIView):
    """Perfil del usuario autenticado (GET / PATCH, acepta avatar)."""

    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_object(self):
        return self.request.user


class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        return Response({"detail": "Contraseña actualizada."})


class AddressViewSet(viewsets.ModelViewSet):
    """Direcciones guardadas del usuario."""

    serializer_class = AddressSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
