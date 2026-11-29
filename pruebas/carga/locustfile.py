"""
Usuarios virtuales de YonkeParts para pruebas de carga (Locust).

Mezcla parecida a la real:
- 6 de cada 10 son visitantes: abren el inicio de su ciudad, buscan, ven piezas y tiendas, tocan WhatsApp.
- 2 de cada 10 son compradores con cuenta: su panel, «Busco una pieza», favoritos, notificaciones.
- 2 de cada 10 son vendedores: sus piezas, lo que les piden, estadísticas y pedidos.

Cada petición tiene un nombre corto (por ejemplo «Inicio» o «Buscar piezas») para que el reporte se lea fácil.
"""
import random

from locust import HttpUser, between, task

BUSQUEDAS = ["alternador", "balatas", "faro tsuru", "marcha", "radiador", "transmision", "amortiguador", "espejo",
             "mofle", "calavera", "computadora", "rines", "puerta", "bomba gasolina", "jetta", "versa"]
CIUDADES = [("Chihuahua", "Ciudad Juárez"), ("Chihuahua", "Chihuahua")]
PASSWORD = "Demo12345!"


class Visitante(HttpUser):
    """Alguien que llega de Facebook o Google buscando una pieza."""

    weight = 6
    wait_time = between(1, 4)  # Segundos que «lee» la página antes de la siguiente acción

    def on_start(self):
        self.client.headers["User-Agent"] = "Mozilla/5.0 (Linux; Android 13) PruebaDeCarga"
        self.estado, self.ciudad = random.choice(CIUDADES)
        self.piezas = []

    @task(4)
    def inicio(self):
        with self.client.get("/api/home/", params={"state": self.estado, "city": self.ciudad}, name="Inicio", catch_response=True) as r:
            if r.status_code != 200 or "banners" not in r.text:
                r.failure(f"El inicio respondió {r.status_code}")
                return
            data = r.json()
            ads = [b["ad_id"] for b in data.get("banners", []) if b.get("ad_id")][:2]
            if ads:
                self.client.post("/api/ads/impressions/", json={"ads": ads}, name="Vista de anuncio")

    @task(6)
    def buscar(self):
        with self.client.get("/api/parts/", params={"q": random.choice(BUSQUEDAS)}, name="Buscar piezas", catch_response=True) as r:
            if r.status_code == 200:
                self.piezas = [p["id"] for p in r.json().get("results", [])] or self.piezas
            else:
                r.failure(f"La búsqueda respondió {r.status_code}")

    @task(5)
    def ver_pieza(self):
        if not self.piezas:
            return self.buscar()
        pieza = random.choice(self.piezas)
        self.client.get(f"/api/parts/{pieza}/", name="Ver pieza")
        if random.random() < 0.3:  # 3 de cada 10 tocan WhatsApp
            self.client.post("/api/leads/", json={"kind": "whatsapp", "part": pieza}, name="Clic en WhatsApp")

    @task(2)
    def tiendas(self):
        self.client.get("/api/stores/", name="Directorio de tiendas")

    @task(1)
    def mapa(self):
        self.client.get("/api/parts/", params={"has_location": "true", "page_size": 100}, name="Mapa de piezas")

    @task(1)
    def compartir(self):
        if self.piezas:
            self.client.get(f"/seo/partes/{random.choice(self.piezas)}", headers={"User-Agent": "WhatsApp/2.23"}, name="Vista previa en WhatsApp")


class _ConCuenta(HttpUser):
    abstract = True
    usuario = ""

    def on_start(self):
        r = self.client.post("/api/auth/login/", json={"login": self.usuario, "password": PASSWORD}, name="Iniciar sesión")
        if r.status_code == 200:
            self.client.headers["Authorization"] = f"Bearer {r.json()['tokens']['access']}"

    def panel_comun(self):
        self.client.get("/api/auth/me/", name="Mi cuenta")
        self.client.get("/api/notifications/summary/", name="Campana de notificaciones")


class Comprador(_ConCuenta):
    weight = 2
    wait_time = between(2, 5)
    usuario = "comprador"

    @task(3)
    def panel(self):
        self.panel_comun()
        self.client.get("/api/wanted/", name="Mis búsquedas (Busco una pieza)")

    @task(3)
    def buscar(self):
        self.client.get("/api/parts/", params={"q": random.choice(BUSQUEDAS)}, name="Buscar piezas")

    @task(1)
    def favoritos(self):
        self.client.get("/api/favorites/", name="Favoritos")

    @task(1)
    def carrito(self):
        self.client.get("/api/cart/", name="Carrito")


class Vendedor(_ConCuenta):
    weight = 2
    wait_time = between(2, 6)
    usuario = "vendedor"

    @task(3)
    def mis_piezas(self):
        self.panel_comun()
        self.client.get("/api/parts/mine/", params={"page_size": 50}, name="Mis piezas")

    @task(2)
    def piden_piezas(self):
        self.client.get("/api/wanted/inbox/", name="Piden piezas")

    @task(1)
    def estadisticas(self):
        self.client.get("/api/leads/stats/", params={"days": 30}, name="Estadísticas")

    @task(1)
    def pedidos(self):
        self.client.get("/api/orders/sales/", name="Pedidos")
