from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import serializers

from apps.accounts.serializers import PublicUserSerializer
from apps.stores.serializers import StoreMiniSerializer

from .models import StoreMember

User = get_user_model()
PERMISSION_FIELDS = list(StoreMember.PERMISSIONS)


class MemberSerializer(serializers.ModelSerializer):
    user = PublicUserSerializer(read_only=True)
    store = StoreMiniSerializer(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    open_orders = serializers.IntegerField(read_only=True, default=0)
    completed_month = serializers.IntegerField(read_only=True, default=0)
    completed_total = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = StoreMember
        fields = [
            "id", "user", "store", "title", "is_champion", "specialty", "status", "status_label", *PERMISSION_FIELDS,
            "joined_at", "left_at", "created_at", "open_orders", "completed_month", "completed_total",
        ]
        read_only_fields = ["id", "user", "store", "joined_at", "left_at", "created_at"]

    def validate_status(self, value):
        # El dueño solo puede dar de alta (activo) o de baja; la aceptación la hace el empleado
        current = self.instance.status if self.instance else None
        if value == StoreMember.Status.ACTIVE and current not in (StoreMember.Status.ACTIVE, StoreMember.Status.INACTIVE):
            raise serializers.ValidationError("Solo puedes reactivar a alguien que ya aceptó la invitación.")
        if value not in (StoreMember.Status.ACTIVE, StoreMember.Status.INACTIVE):
            raise serializers.ValidationError("Estado inválido.")
        return value


class InviteSerializer(serializers.Serializer):
    login = serializers.CharField(help_text="Usuario o correo de la persona")
    title = serializers.CharField(max_length=60, required=False, default="Empleado")
    specialty = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    is_champion = serializers.BooleanField(required=False, default=False)
    can_manage_orders = serializers.BooleanField(required=False, default=True)
    can_assign_orders = serializers.BooleanField(required=False, default=False)
    can_manage_parts = serializers.BooleanField(required=False, default=False)
    can_view_finances = serializers.BooleanField(required=False, default=False)
    can_cancel_orders = serializers.BooleanField(required=False, default=False)

    def validate_login(self, value):
        value = value.strip()
        user = User.objects.filter(Q(username__iexact=value) | Q(email__iexact=value), is_active=True).first()
        if user is None:
            raise serializers.ValidationError(
                "No encontramos una cuenta con ese usuario o correo. Pídele que se registre primero en YonkeParts."
            )
        return user


class InvitationSerializer(serializers.ModelSerializer):
    """Lo que ve el empleado: invitaciones y tiendas donde trabaja."""

    store = StoreMiniSerializer(read_only=True)
    owner = serializers.CharField(source="store.owner.username", read_only=True)
    invited_by = serializers.CharField(source="invited_by.username", read_only=True, default=None)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    open_orders = serializers.IntegerField(read_only=True, default=0)
    completed_month = serializers.IntegerField(read_only=True, default=0)
    completed_total = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = StoreMember
        fields = [
            "id", "store", "owner", "invited_by", "title", "specialty", "is_champion", "status", "status_label",
            *PERMISSION_FIELDS, "joined_at", "created_at", "open_orders", "completed_month", "completed_total",
        ]


class ChampionSerializer(serializers.ModelSerializer):
    """Miembros destacados en la página pública de la tienda."""

    username = serializers.CharField(source="user.username", read_only=True)
    name = serializers.SerializerMethodField()
    avatar = serializers.ImageField(source="user.avatar", read_only=True)

    class Meta:
        model = StoreMember
        fields = ["id", "username", "name", "avatar", "title", "specialty"]

    def get_name(self, obj):
        return obj.user.first_name or obj.user.username
