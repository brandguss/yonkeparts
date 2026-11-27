"""Permisos reutilizables basados en el rol del usuario."""
from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsAdminRole(BasePermission):
    """Solo usuarios con rol administrador (o superusuario)."""

    message = "Esta acción es solo para administradores."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_admin_role)


class IsModeratorOrAdmin(BasePermission):
    """Moderadores y administradores."""

    message = "Esta acción es solo para moderadores o administradores."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_moderator_role)


class ModeratorReadAdminWrite(BasePermission):
    """Moderadores pueden consultar; solo administradores pueden modificar."""

    message = "Solo un administrador puede modificar esto."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return user.is_moderator_role
        return user.is_admin_role


class IsOwnerOrAdmin(BasePermission):
    """
    Lectura libre. Escritura solo para el dueño del objeto o un administrador.
    La vista define `owner_field` (ej. "owner", "seller", "store__owner").
    """

    message = "No tienes permiso para modificar este recurso."

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if not user.is_authenticated:
            return False
        if user.is_admin_role:
            return True
        owner = obj
        for attr in getattr(view, "owner_field", "owner").split("__"):
            owner = getattr(owner, attr, None)
        return owner == user
