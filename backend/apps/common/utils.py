"""Utilidades compartidas."""
import secrets
import string
from io import BytesIO
from uuid import uuid4

from django.core.files.base import ContentFile
from django.utils.text import slugify
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework.exceptions import ValidationError

# Seguridad de imágenes (lo detectaron las pruebas de ataque):
# - Solo formatos de foto reales; un HTML o SVG renombrado a .jpg se rechaza.
# - Límite de píxeles: una imagen «bomba» pesa poco pero al abrirla llena la memoria del servidor.
#   40 millones de píxeles alcanzan para fotos de celular de 108 MP reducidas por el propio teléfono.
MAX_IMAGE_PIXELS = 40_000_000
ALLOWED_IMAGE_FORMATS = {"JPEG", "MPO", "PNG", "WEBP", "GIF", "BMP"}
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS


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
    if hasattr(uploaded, "seek"):
        uploaded.seek(0)
    try:
        img = Image.open(uploaded)
        # Se revisa antes de decodificar: Image.open solo lee el encabezado
        if img.format not in ALLOWED_IMAGE_FORMATS:
            raise ValidationError("Sube una foto en JPG, PNG o WebP.")
        if img.width * img.height > MAX_IMAGE_PIXELS:
            raise ValidationError("La imagen es demasiado grande. Usa una foto de máximo 40 megapíxeles.")
        img.load()
    except ValidationError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError):
        raise ValidationError("El archivo no es una imagen válida. Sube una foto en JPG, PNG o WebP.") from None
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


def map_point(address, exact=False):
    """
    Punto para el mapa público.
    - exact=True (tiendas): coordenadas tal cual.
    - exact=False (vendedores particulares): se redondea a ~1 km para no exponer su domicilio.
    """
    if not address or address.latitude is None or address.longitude is None:
        return None
    lat, lng = float(address.latitude), float(address.longitude)
    if not exact:
        lat, lng = round(lat, 2), round(lng, 2)
    return {"lat": lat, "lng": lng, "approx": not exact}


def whatsapp_number(value):
    """Normaliza un teléfono mexicano a formato internacional para wa.me (52 + 10 dígitos)."""
    digits = "".join(c for c in (value or "") if c.isdigit())
    if len(digits) == 10:
        return "52" + digits
    if len(digits) == 13 and digits.startswith("521"):
        return "52" + digits[3:]
    if len(digits) == 12 and digits.startswith("52"):
        return digits
    return digits or None
