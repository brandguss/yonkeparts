"""
Seguridad (complementa pruebas/e2e/08-seguridad.spec.js, que corre con los límites de peticiones apagados):
- Fuerza bruta: el inicio de sesión se bloquea tras varios intentos.
- Imágenes: archivos que no son foto o «bombas» se rechazan con 400 en todos los lugares donde se sube algo.
- Moderación: una pieza o un auto pausado por un moderador no lo reactiva el vendedor.
"""
import io

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework import serializers as drf_serializers

from apps.accounts.models import User
from apps.catalog.models import Part
from apps.common.utils import optimize_image
from apps.orders.tests import BaseAPITest


def _png(width, height, mode="RGB"):
    buf = io.BytesIO()
    Image.new(mode, (width, height)).save(buf, "PNG")
    return SimpleUploadedFile("foto.png", buf.getvalue(), content_type="image/png")


class BruteForceTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        cache.clear()

    def test_login_is_throttled(self):
        from rest_framework.throttling import ScopedRateThrottle

        original = ScopedRateThrottle.THROTTLE_RATES
        ScopedRateThrottle.THROTTLE_RATES = {**original, "login": "5/min"}  # El límite real es 10/min (THROTTLE_LOGIN)
        try:
            codes = [self.client.post("/api/auth/login/", {"login": "nadie", "password": f"x{i}"}, format="json").status_code for i in range(8)]
        finally:
            ScopedRateThrottle.THROTTLE_RATES = original
        self.assertEqual(codes[:5], [401] * 5)
        self.assertIn(429, codes[5:], "Se pudieron intentar contraseñas sin límite")


class ImageSecurityTests(BaseAPITest):
    def test_rejects_non_images_and_bombs(self):
        fake = SimpleUploadedFile("foto.jpg", b"<html><script>alert(1)</script></html>", content_type="image/jpeg")
        svg = SimpleUploadedFile("foto.svg", b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>', content_type="image/svg+xml")
        for bad in (fake, svg, _png(9000, 9000, "1")):  # 81 MP en blanco y negro: pesa poco, ocupa mucho al abrirse
            with self.assertRaises(drf_serializers.ValidationError):
                optimize_image(bad)
        self.assertTrue(optimize_image(_png(800, 600)).name.endswith(".webp"))

    @override_settings(MEDIA_ROOT="/tmp/yp-test-media")
    def test_wanted_request_with_fake_image_is_400(self):
        self.auth(self.register("buscador"))
        fake = SimpleUploadedFile("foto.jpg", b"no soy una imagen", content_type="image/jpeg")
        res = self.client.post("/api/wanted/", {"title": "Faro izquierdo", "state": "Chihuahua", "city": "Ciudad Juárez", "image": fake}, format="multipart")
        self.assertEqual(res.status_code, 400)


@override_settings(MEDIA_ROOT="/tmp/yp-test-media")
class ModerationTests(BaseAPITest):
    def test_seller_cannot_reactivate_moderated_part(self):
        seller_token = self.register("vendedor1")
        part_id = self._publish(seller_token)
        mod = User.objects.create_user(username="mod", email="mod@x.mx", password="Mod.12345!", role=User.Role.MODERATOR)
        self.auth(self.register("denunciante"))
        report = self.client.post("/api/reports/", {"target_type": "part", "part": part_id, "reason": "fraude", "description": "Robada"}, format="json")
        self.assertEqual(report.status_code, 201, report.data)
        self.client.force_authenticate(mod)
        self.client.post(f"/api/panel/reports/{report.data['id']}/resolve/", {"status": "resuelto", "action": "pause_part"}, format="json")
        self.client.force_authenticate(None)

        self.auth(seller_token)
        res = self.client.patch(f"/api/parts/{part_id}/", {"status": "activa"}, format="json")
        self.assertEqual(res.status_code, 400)
        part = Part.objects.get(pk=part_id)
        part.status = Part.Status.ACTIVE  # Ni guardando directo (otros caminos: «sigue disponible», deshacer venta…)
        part.save()
        self.assertEqual(Part.objects.get(pk=part_id).status, Part.Status.PAUSED)

        # El moderador sí la puede liberar
        self.client.force_authenticate(mod)
        self.client.post(f"/api/panel/reports/{report.data['id']}/resolve/", {"status": "resuelto", "action": "restore_part"}, format="json")
        self.assertEqual(Part.objects.get(pk=part_id).status, Part.Status.ACTIVE)
