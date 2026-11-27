"""Generación de códigos QR como data URL (PNG en base64)."""
import base64
from io import BytesIO

import qrcode


def qr_data_url(data: str) -> str:
    qr = qrcode.QRCode(box_size=8, border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#1D2128", back_color="white")
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def qr_png_bytes(data: str) -> bytes:
    """El mismo QR como PNG en bytes (para incrustarlo en correos)."""
    url = qr_data_url(data)
    return base64.b64decode(url.split(",", 1)[1])
