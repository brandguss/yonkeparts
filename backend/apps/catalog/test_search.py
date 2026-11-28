"""Búsqueda sin acentos, con plurales, sinónimos, números de parte y orden por título."""
from django.test import override_settings

from apps.orders.tests import BaseAPITest

from .models import Part


@override_settings(MEDIA_ROOT="/tmp/yp-test-media")
class SearchTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        part_id = self._publish(self.register("buscador"))
        self.client.credentials()
        base = Part.objects.get(pk=part_id)
        self.alternador = base
        self.mofle = self._clone(base, "Silenciador para Jetta A4", "Original, sin golpes.", part_number="1J0-253-209")
        self.suspension = self._clone(base, "Kit de suspensión delantera", "Incluye amortiguadores y balatas.")

    def _clone(self, base, title, description, part_number=""):
        base.pk = None
        base.id = None
        base.title, base.description, base.part_number = title, description, part_number
        base.save()
        return Part.objects.get(pk=base.pk)

    def _titles(self, q):
        return [p["title"] for p in self.client.get("/api/parts/", {"q": q}).data["results"]]

    def test_accents_plurals_and_synonyms(self):
        self.assertEqual(self._titles("suspension"), ["Kit de suspensión delantera"])
        self.assertIn("Kit de suspensión delantera", self._titles("balata"))  # balatas en la descripción
        self.assertEqual(self._titles("mofle jetta"), ["Silenciador para Jetta A4"])  # sinónimo
        self.assertEqual(self._titles("alternadores"), ["Alternador Tsuru"])  # plural
        self.assertEqual(self._titles("alter"), ["Alternador Tsuru"])  # mientras escribe
        self.assertEqual(self._titles("1J0253209"), ["Silenciador para Jetta A4"])  # número de parte sin guiones
        self.assertEqual(self._titles("para el"), self._titles(""))  # solo palabras de relleno: no filtra

    def test_title_matches_first(self):
        self._clone(self.alternador, "Banda de accesorios", "Para alternador y bomba de agua.")
        self.assertEqual(self._titles("alternador")[0], "Alternador Tsuru")
