"""Reglas de consentimiento, exportación y supresión de datos."""
from django.conf import settings
from django.db import transaction
from rest_framework.exceptions import PermissionDenied

from .models import Consent, LegalDocument


def client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def current_required_documents():
    return LegalDocument.objects.filter(is_current=True, kind__in=LegalDocument.REQUIRED_KINDS)


def pending_documents(user):
    """Documentos obligatorios vigentes que el usuario todavía no acepta."""
    if not user or not user.is_authenticated:
        return LegalDocument.objects.none()
    return current_required_documents().exclude(consents__user=user)


def record_consents(user, request, documents, method):
    ip = client_ip(request)
    agent = (request.META.get("HTTP_USER_AGENT") or "")[:300]
    for doc in documents:
        Consent.objects.get_or_create(
            user=user, document=doc, defaults={"method": method, "ip_address": ip, "user_agent": agent}
        )


def require_current_consent(user):
    """Bloquea operaciones (comprar, publicar, pagar planes) si faltan aceptaciones vigentes."""
    if pending_documents(user).exists():
        raise PermissionDenied(
            "Para continuar debes aceptar la versión vigente de los Términos y Condiciones y del Aviso de Privacidad."
        )


def legal_identity():
    """Datos del responsable que se insertan en los documentos ({{razon_social}}, etc.)."""
    return {
        "razon_social": settings.LEGAL["NAME"],
        "nombre_comercial": "YonkeParts",
        "domicilio": settings.LEGAL["ADDRESS"],
        "correo_privacidad": settings.LEGAL["PRIVACY_EMAIL"],
        "correo_soporte": settings.LEGAL["SUPPORT_EMAIL"],
        "telefono": settings.LEGAL["PHONE"],
        "sitio": settings.FRONTEND_URL,
        "jurisdiccion": settings.LEGAL["JURISDICTION"],
        "tarifa_pago_protegido": str(settings.YP["PROTECTED_FEE_PERCENT"]),
        "tarifa_minima": str(settings.YP["PROTECTED_FEE_MIN"]),
    }


def render_content(text):
    for key, value in legal_identity().items():
        text = text.replace("{{" + key + "}}", value)
    return text


def export_user_data(user):
    """Derecho de acceso: todos los datos personales del usuario en un JSON descargable."""
    from apps.accounts.serializers import AddressSerializer
    from apps.reviews.models import Review

    orders_bought = user.purchases.prefetch_related("items")
    return {
        "perfil": {
            "usuario": user.username,
            "correo": user.email,
            "nombre": user.first_name,
            "apellidos": user.last_name,
            "telefono": user.phone,
            "whatsapp": user.whatsapp,
            "rol": user.role,
            "fecha_alta": user.date_joined.isoformat(),
            "ultimo_acceso": user.last_login.isoformat() if user.last_login else None,
            "inicio_con_google": bool(user.google_sub),
            "acepta_promociones": user.marketing_opt_in,
        },
        "direcciones": AddressSerializer(user.addresses.all(), many=True).data,
        "tiendas": list(user.stores.values("name", "slug", "phone", "whatsapp", "email", "created_at")),
        "piezas_publicadas": list(user.parts.values("id", "title", "price", "status", "created_at")),
        "compras": [
            {
                "folio": o.code,
                "estado": o.get_status_display(),
                "total": str(o.total),
                "fecha": o.created_at.isoformat(),
                "piezas": [{"titulo": i.title, "cantidad": i.quantity, "importe": str(i.line_total)} for i in o.items.all()],
            }
            for o in orders_bought
        ],
        "ventas": list(user.sales.values("code", "status", "total", "created_at")),
        "pagos": list(user.payments.values("checkout_id", "amount", "status", "card_brand", "card_last4", "created_at")),
        "calificaciones": list(Review.objects.filter(author=user).values("part__title", "rating", "comment", "created_at")),
        "consentimientos": [
            {
                "documento": str(c.document),
                "aceptado": c.accepted_at.isoformat(),
                "ip": c.ip_address,
                "medio": c.get_method_display(),
            }
            for c in user.consents.select_related("document")
        ],
    }


@transaction.atomic
def anonymize_user(user):
    """
    Derecho de cancelación: elimina o disocia los datos personales del usuario.
    Los pedidos se conservan (sin datos de contacto) por obligaciones fiscales y de consumo.
    """
    from apps.catalog.models import Part

    if user.avatar:
        user.avatar.delete(save=False)
    Part.objects.filter(seller=user).update(status=Part.Status.PAUSED)
    user.stores.update(is_active=False, phone="", whatsapp="", email="")
    user.addresses.all().update(street="", references="", postal_code="", latitude=None, longitude=None)
    user.cart_items.all().delete()
    user.username = f"eliminado-{user.pk}"
    user.email = f"eliminado-{user.pk}@usuarios.invalid"
    user.first_name = user.last_name = user.phone = user.whatsapp = ""
    user.google_sub = None
    user.avatar = None
    user.marketing_opt_in = False
    user.is_active = False
    user.set_unusable_password()
    user.save()
    return user
