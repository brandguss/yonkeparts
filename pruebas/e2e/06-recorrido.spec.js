/**
 * Recorrido por todas las pantallas de cada tipo de usuario: cada una debe abrir con su título,
 * sin errores de JavaScript ni respuestas 500 del servidor (lo revisa el vigilante de ayudantes.js).
 */
const { test, expect, entrarComo } = require("./ayudantes");

const RUTAS = {
  comprador: ["/panel", "/mis-compras", "/panel/busco", "/panel/favoritos", "/panel/garage", "/panel/alertas", "/panel/perfil", "/panel/direcciones", "/notificaciones", "/carrito"],
  vendedor: [
    "/panel", "/panel/piezas", "/panel/solicitudes", "/panel/pedidos", "/panel/ventas-directas", "/panel/paquetes", "/panel/estadisticas",
    "/panel/importar", "/panel/autos", "/panel/tiendas", "/panel/equipo", "/panel/anuncios", "/panel/anunciarme", "/panel/plan",
  ],
  empleado: ["/panel", "/panel/trabajo", "/panel/pedidos"],
  admin: ["/admin", "/admin/usuarios", "/admin/tiendas", "/admin/reportes", "/admin/calificaciones", "/admin/publicidad", "/admin/anuncios", "/admin/ingresos", "/admin/privacidad"],
};

for (const [usuario, rutas] of Object.entries(RUTAS)) {
  test(`Recorrido de ${usuario}: ${rutas.length} pantallas abren sin errores`, async ({ page }) => {
    await entrarComo(page, usuario);
    for (const ruta of rutas) {
      await page.goto(ruta);
      await expect(page.locator("main h1, .admin-main h1, h1").first(), `${ruta} no cargó`).toBeVisible();
      await expect(page.getByText("Esta página no existe"), `${ruta} no existe`).toHaveCount(0);
      await page.waitForLoadState("networkidle");
    }
  });
}
