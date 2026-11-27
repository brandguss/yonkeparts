"""
Envío de notificaciones: siempre en la app y, si el usuario lo permite, por correo.

Los correos se envían al confirmar la transacción (transaction.on_commit) y nunca rompen el flujo
si el servidor de correo falla. Para mucho volumen, conviene moverlos a una cola (Celery / RQ).
"""
import logging
from email.mime.image import MIMEImage

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string
from django.utils.html import strip_tags

from .models import Notification, NotificationPreference

logger = logging.getLogger(__name__)


def _can_email(user):
    return bool(user.is_active and user.email and not user.email.endswith(".invalid"))


def send_email(to, subject, template, context, inline_images=None):
    """Envía un correo HTML (con versión de texto). inline_images: {cid: bytes PNG} para mostrar el QR."""
    context = {"site": settings.FRONTEND_URL, "brand": "YonkeParts", **context}
    html = render_to_string(f"notifications/email/{template}.html", context)
    text = strip_tags(html).replace("\n\n\n", "\n")
    msg = EmailMultiAlternatives(f"{subject} · YonkeParts", text, settings.DEFAULT_FROM_EMAIL, [to])
    msg.attach_alternative(html, "text/html")
    if inline_images:
        msg.mixed_subtype = "related"
        for cid, data in inline_images.items():
            image = MIMEImage(data, _subtype="png")
            image.add_header("Content-ID", f"<{cid}>")
            image.add_header("Content-Disposition", "inline", filename=f"{cid}.png")
            msg.attach(image)
    try:
        msg.send()
    except Exception:  # El correo nunca debe tumbar una compra
        logger.exception("No se pudo enviar el correo '%s' a %s", subject, to)


def notify(user, kind, title, body="", link="", icon="fa-bell", email=None):
    """
    Crea la notificación en la app y, opcionalmente, manda correo.
    email = {"template": "...", "subject": "...", "context": {...}, "pref": "email_purchases", "inline_images": {...}}
    pref=None significa correo transaccional que siempre se envía (ej. respuesta ARCO).
    """
    notification = Notification.objects.create(
        user=user, kind=kind, title=title[:150], body=body[:300], link=link[:300], icon=icon
    )
    if email and _can_email(user):
        pref = email.get("pref")
        if pref is None or getattr(NotificationPreference.for_user(user), pref, False):
            context = {"user": user, "title": title, "body": body, "link": f"{settings.FRONTEND_URL}{link}" if link else "", **email.get("context", {})}
            transaction.on_commit(
                lambda: send_email(user.email, email["subject"], email["template"], context, email.get("inline_images"))
            )
    return notification
