import hashlib
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import LeadEvent

DEDUPE_MINUTES = 30


def visitor_hash(request):
    """Hash diario de IP + navegador. Cambia cada día y no se puede revertir."""
    ip = (request.META.get("HTTP_X_FORWARDED_FOR") or request.META.get("REMOTE_ADDR") or "").split(",")[0].strip()
    ua = request.META.get("HTTP_USER_AGENT", "")[:200]
    raw = f"{settings.SECRET_KEY}|{timezone.localdate()}|{ip}|{ua}"
    return hashlib.sha256(raw.encode()).hexdigest()


def record(request, kind, *, seller, part=None, store=None, vehicle=None, bundle=None):
    """Registra el evento si no es el propio vendedor y no se repitió en los últimos 30 min."""
    user = request.user if request.user.is_authenticated else None
    if user and user.id == seller.id:
        return None
    visitor = visitor_hash(request)
    window = timezone.now() - timedelta(minutes=DEDUPE_MINUTES if kind != LeadEvent.Kind.VIEW else 60 * 24)
    duplicate = LeadEvent.objects.filter(
        kind=kind, visitor=visitor, part=part, store=store, vehicle=vehicle, bundle=bundle, created_at__gte=window
    ).exists()
    if duplicate:
        return None
    return LeadEvent.objects.create(
        kind=kind, seller=seller, part=part, store=store, vehicle=vehicle, bundle=bundle, user=user, visitor=visitor
    )
