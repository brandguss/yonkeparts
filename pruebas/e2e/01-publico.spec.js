/**
 * Lo que ve un visitante sin cuenta: inicio, búsqueda, detalle de pieza, páginas públicas y SEO.
 */
const { test, expect, comoVisitante } = require("./ayudantes");

test.describe("Visitante", () => {
  test.beforeEach(async ({ page }) => {
    await comoVisitante(page);
  });

  test("El inicio carga con carrusel, accesos rápidos y piezas @celular", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator(".ad-carousel")).toBeVisible();
    await expect(page.getByRole("link", { name: /Pídela/ })).toBeVisible();
    await expect(page.locator(".part-tag").first()).toBeVisible();
    // Nada se sale de la pantalla a lo ancho (problema típico en celular)
    const desborde = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(desborde, "La página se desborda a lo ancho").toBeLessThanOrEqual(1);
  });

  test("La búsqueda entiende acentos, plurales y sinónimos", async ({ page }) => {
    const casos = [
      ["transmision", "Transmisión automática completa"], // sin acento
      ["balata", "Juego de balatas delanteras"], // singular vs plural
      ["arrancador", "Marcha (motor de arranque)"], // sinónimo
      ["retrovisor", "Espejo lateral eléctrico"], // sinónimo
    ];
    for (const [busqueda, esperado] of casos) {
      await page.goto(`/buscar?q=${encodeURIComponent(busqueda)}`);
      await expect(page.locator(".part-tag").filter({ hasText: esperado }).first(), `«${busqueda}» debería encontrar «${esperado}»`).toBeVisible();
    }
  });

  test("Una búsqueda sin resultados ofrece pedir la pieza", async ({ page }) => {
    await page.goto("/buscar?q=turbocompresor%20lamborghini");
    await expect(page.getByText("No encontramos piezas con esos filtros")).toBeVisible();
    await expect(page.getByRole("link", { name: /Pídela a los yonkes/ })).toBeVisible();
  });

  test("El detalle de una pieza muestra precio y contacto por WhatsApp @celular", async ({ page }) => {
    await page.goto("/buscar?q=alternador");
    await page.locator(".part-tag").filter({ hasText: "Alternador 90A original" }).first().click();
    await expect(page.getByRole("heading", { level: 1, name: /Alternador 90A original/ })).toBeVisible();
    await expect(page.getByText("$1,450").first()).toBeVisible();
    await expect(page.getByRole("link", { name: /WhatsApp/ }).first()).toBeVisible();
  });

  test("Las páginas públicas abren sin errores", async ({ page }) => {
    const paginas = ["/tiendas", "/autos", "/vender", "/terminos", "/privacidad", "/insignias", "/buscar?vista=mapa", "/tiendas/yonke-el-guero"];
    for (const ruta of paginas) {
      const res = await page.goto(ruta);
      expect(res.status(), `${ruta} respondió ${res.status()}`).toBeLessThan(400);
      await expect(page.locator("h1").first(), `${ruta} no muestra título`).toBeVisible();
      await expect(page.getByText(/Esta página no existe/)).toHaveCount(0);
    }
  });

  test("Al compartir una pieza, WhatsApp recibe foto, título y precio", async ({ request }) => {
    const parts = await (await request.get("http://127.0.0.1:8100/api/parts/?q=alternador")).json();
    const id = parts.results[0].id;
    const html = await (await request.get(`http://127.0.0.1:5180/seo/partes/${id}`, { headers: { "User-Agent": "WhatsApp/2.23" } })).text();
    expect(html).toContain('property="og:title" content="Alternador 90A original"');
    expect(html).toContain('property="og:image"');
    expect(html).toContain("product:price:amount");
    const sitemap = await (await request.get("http://127.0.0.1:5180/sitemap.xml")).text();
    expect(sitemap).toContain(`/partes/${id}</loc>`);
    const robots = await (await request.get("http://127.0.0.1:5180/robots.txt")).text();
    expect(robots).toContain("Disallow: /panel");
  });
});
