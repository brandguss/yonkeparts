"""Serializadores de cuentas: registro, login, perfil y direcciones."""
import re

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Address

User = get_user_model()
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.]{3,30}$")


def tokens_for(user):
    """Genera par de tokens JWT con claims útiles para el frontend."""
    refresh = RefreshToken.for_user(user)
    refresh["username"] = user.username
    refresh["role"] = user.role
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


class PublicUserSerializer(serializers.ModelSerializer):
    """Datos públicos de un usuario (vendedor)."""

    class Meta:
        model = User
        fields = ["id", "username", "first_name", "avatar", "is_verified", "date_joined"]


class UserSerializer(serializers.ModelSerializer):
    """Perfil del usuario autenticado."""

    full_name = serializers.CharField(source="display_name", read_only=True)
    is_admin = serializers.BooleanField(source="is_admin_role", read_only=True)
    is_moderator = serializers.BooleanField(source="is_moderator_role", read_only=True)
    stores_count = serializers.SerializerMethodField()
    has_password = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "username", "email", "first_name", "last_name", "full_name", "phone", "whatsapp",
            "avatar", "plan", "role", "is_verified", "is_admin", "is_moderator", "stores_count",
            "has_password", "marketing_opt_in", "accepts_online_payment", "pending_legal", "date_joined",
            "parts_count", "work_count",
        ]
        read_only_fields = ["id", "username", "email", "role", "is_verified", "marketing_opt_in", "date_joined"]

    plan = serializers.SerializerMethodField()
    pending_legal = serializers.SerializerMethodField()
    parts_count = serializers.SerializerMethodField()
    work_count = serializers.SerializerMethodField()

    def get_parts_count(self, obj):
        """Piezas publicadas alguna vez (no borradas): el menú del panel muestra lo de vendedor si hay."""
        return obj.parts.count()

    def get_work_count(self, obj):
        """Tiendas donde trabaja o tiene invitación (para mostrar «Tiendas donde trabajo»)."""
        return obj.memberships.filter(status__in=["activo", "invitado"]).count()

    def get_pending_legal(self, obj):
        """Documentos vigentes que aún debe aceptar (el frontend muestra un aviso obligatorio)."""
        from apps.legal.serializers import LegalDocumentSummarySerializer
        from apps.legal.services import pending_documents

        data = LegalDocumentSummarySerializer(pending_documents(obj), many=True).data
        accepted_kinds = set(obj.consents.values_list("document__kind", flat=True))
        for doc in data:
            doc["is_update"] = doc["kind"] in accepted_kinds  # Ya había aceptado una versión anterior
        return data

    def get_plan(self, obj):
        from apps.billing.services import get_plan

        plan = get_plan(obj)
        return {
            "code": plan.code, "name": plan.name, "has_badge": plan.has_badge,
            "can_bulk_import": plan.can_bulk_import, "max_staff": plan.max_staff, "has_stats": plan.has_stats,
        }

    def validate_avatar(self, value):
        """Recorta a máx. 512 px, corrige orientación y quita metadatos de la foto de perfil."""
        if not value:
            return value
        from django.conf import settings

        from apps.common.utils import optimize_image

        if value.size > settings.YP["MAX_IMAGE_MB"] * 1024 * 1024:
            raise serializers.ValidationError(f"La foto debe pesar máximo {settings.YP['MAX_IMAGE_MB']} MB.")
        return optimize_image(value, max_side=512)

    def update(self, instance, validated_data):
        # Si se reemplaza o se quita la foto, borra el archivo anterior
        if "avatar" in validated_data and instance.avatar:
            instance.avatar.delete(save=False)
        return super().update(instance, validated_data)

    def get_stores_count(self, obj):
        return obj.stores.filter(is_active=True).count()

    def get_has_password(self, obj):
        return obj.has_usable_password()


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=30)
    email = serializers.EmailField()
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password2 = serializers.CharField(write_only=True, trim_whitespace=False)
    # Consentimiento expreso (LFPDPPP art. 7: datos financieros/patrimoniales requieren consentimiento expreso)
    accept_terms = serializers.BooleanField()
    marketing_opt_in = serializers.BooleanField(required=False, default=False)

    def validate_accept_terms(self, value):
        if value is not True:
            raise serializers.ValidationError(
                "Debes aceptar los Términos y Condiciones y el Aviso de Privacidad para crear tu cuenta."
            )
        return value

    def validate_username(self, value):
        value = value.strip()
        if not USERNAME_RE.match(value):
            raise serializers.ValidationError(
                "Usa de 3 a 30 caracteres: letras, números, punto o guion bajo."
            )
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("Ese nombre de usuario ya está en uso.")
        return value

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Ya existe una cuenta con ese correo.")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password2"]:
            raise serializers.ValidationError({"password2": "Las contraseñas no coinciden."})
        # Validadores de Django: longitud, similitud con datos del usuario, comunes, numéricas
        temp_user = User(
            username=attrs["username"],
            email=attrs["email"],
            first_name=attrs.get("first_name", ""),
            last_name=attrs.get("last_name", ""),
        )
        try:
            validate_password(attrs["password"], temp_user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})
        return attrs

    def create(self, validated_data):
        from django.utils import timezone

        validated_data.pop("password2")
        validated_data.pop("accept_terms")
        if validated_data.get("marketing_opt_in"):
            validated_data["marketing_opt_in_at"] = timezone.now()
        return User.objects.create_user(**validated_data)


class LoginSerializer(serializers.Serializer):
    login = serializers.CharField(help_text="Usuario o correo")
    password = serializers.CharField(trim_whitespace=False)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(trim_whitespace=False, required=False, allow_blank=True)
    new_password = serializers.CharField(trim_whitespace=False)
    new_password2 = serializers.CharField(trim_whitespace=False)

    def validate(self, attrs):
        user = self.context["request"].user
        # Usuarios creados con Google no tienen contraseña previa
        if user.has_usable_password() and not user.check_password(attrs.get("current_password", "")):
            raise serializers.ValidationError({"current_password": "La contraseña actual no es correcta."})
        if attrs["new_password"] != attrs["new_password2"]:
            raise serializers.ValidationError({"new_password2": "Las contraseñas no coinciden."})
        try:
            validate_password(attrs["new_password"], user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"new_password": list(exc.messages)})
        return attrs


class AddressSerializer(serializers.ModelSerializer):
    full_text = serializers.CharField(read_only=True)

    class Meta:
        model = Address
        exclude = ["user"]
        read_only_fields = ["id", "created_at"]


class PublicAddressSerializer(serializers.ModelSerializer):
    """Ubicación aproximada para mostrar públicamente (sin calle ni número)."""

    class Meta:
        model = Address
        fields = ["state", "city", "neighborhood"]


class AdminUserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="display_name", read_only=True)
    parts_count = serializers.IntegerField(read_only=True)
    stores_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "username", "email", "full_name", "phone", "role", "is_verified",
            "is_active", "is_superuser", "last_login", "date_joined", "parts_count", "stores_count",
        ]
        read_only_fields = [
            "id", "username", "email", "full_name", "phone", "is_superuser",
            "last_login", "date_joined",
        ]
