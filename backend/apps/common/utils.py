"""Utilidades compartidas."""
import secrets
import string
from io import BytesIO
from uuid import uuid4

from django.core.files.base import ContentFile
from django.utils.text import slugify
from PIL import Image, ImageOps


def unique_slugify(instance, value, field="slug", max_length=60):
    """Genera un slug único para el modelo de `instance` agregando sufijos -2, -3..."""
    base = slugify(value)[:max_length] or "item"
    slug = base
    model = instance.__class__
    i = 2
    while model.objects.filter(**{field: slug}).exclude(pk=instance.pk).exists():
        slug = f"{base[: max_length - 6]}-{i}"
        i += 1
    return slug


def random_code(length=8, prefix=""):
    """Código aleatorio en mayúsculas y dígitos (sin caracteres confusos)."""
    alphabet = "".join(c for c in string.ascii_uppercase + string.digits if c not in "O0I1")
    return prefix + "".join(secrets.choice(alphabet) for _ in range(length))


def optimize_image(uploaded, max_side=1600, quality=82):
    """
    Redimensiona, corrige orientación y convierte a WEBP.
    También elimina metadatos EXIF (incluida la ubicación GPS de la foto).
    """
    img = Image.open(uploaded)
    img = ImageOps.exif_transpose(img)
    img.thumbnail((max_side, max_side))
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        background = Image.new("RGB", img.size, (255, 255, 255))
        background.paste(img, mask=img.split()[-1])
        img = background
    elif img.mode != "RGB":
        img = img.convert("RGB")
    buffer = BytesIO()
    img.save(buffer, "WEBP", quality=quality, method=4)
    return ContentFile(buffer.getvalue(), name=f"{uuid4().hex}.webp")
