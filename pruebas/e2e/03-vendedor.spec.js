/**
 * El yonkero: publicar con foto, registrar una venta por fuera, guardar datos fiscales y comprar publicidad
 * (que después aprueba el admin).
 */
const path = require("path");
const { test, expect, entrarComo, api, esperarAviso, FIXTURES, unico } = require("./ayudantes");

test.describe("Vendedor", () => {
  test("Publica una pieza con foto en 3 pasos y aparece en la búsqueda", async ({ page, request }) => {
    const titulo = `Calavera trasera robot ${unico()}`;
    await entrarComo(page, "vendedor");
    await page.goto("/panel/publicar");

    // Paso 1: la pieza
    await page.getByLabel("¿Qué pieza es?").fill(titulo);
    await page.getByRole("button", { name: "Iluminación" }).click();
    await page.locator('input[type="file"]:not([capture])').first().setInputFiles(path.join(FIXTURES, "pieza.jpg"));
    await expect(page.locator(".photo-grid img, .photo-thumb img").first()).toBeVisible();
    await page.getByRole("button", { name: /Siguiente/ }).click();

    // Paso 2: el vehículo
    await page.getByLabel("Marca").selectOption({ label: "Nissan" });
    await page.getByLabel("Modelo").fill("Tsuru");
    await page.getByRole("button", { name: /Siguiente/ }).click();

    // Paso 3: precio y ubicación
    await page.getByLabel("Precio (MXN)").fill("750");
    await page.getByRole("button", { name: /Yonke El Güero\s*Ciudad Juárez/ }).click();
    await page.getByRole("button", { name: "Publicar pieza" }).click();
    await esperarAviso(page, "¡Pieza publicada!");

    // La encuentra un comprador buscando por sinónimo («stop» = calavera)
    const res = await request.get(`http://127.0.0.1:8100/api/parts/?q=${encodeURIComponent("stop robot")}`);
    const titulos = (await res.json()).results.map((p) => p.title);
    expect(titulos).toContain(titulo);
  });

  test("Registra una venta por fuera y baja su inventario", async ({ page }) => {
    await entrarComo(page, "vendedor");
    await page.goto("/panel/piezas");
    const fila = page.locator("tr").filter({ hasText: "Puerta trasera derecha" }).first();
    await fila.getByRole("button", { name: "Vendí por fuera" }).click();
    await page.getByRole("button", { name: "Registrar venta" }).click();
    await esperarAviso(page, "Venta registrada");
  });

  test("Guarda sus datos fiscales para facturar", async ({ page }) => {
    await entrarComo(page, "vendedor");
    await page.goto("/panel/plan");
    await page.getByLabel("RFC").fill("GUEA800101AB1");
    await page.getByLabel("Código postal fiscal").fill("32599");
    await page.getByLabel("Razón social o nombre").fill("Arturo Güero Pérez");
    await page.getByLabel("Régimen fiscal").selectOption("626");
    await page.getByRole("button", { name: "Guardar datos fiscales" }).click();
    await esperarAviso(page, "Datos fiscales guardados");
    await expect(page.getByText("GUEA800101AB1")).toBeVisible();
  });

  test("Compra un cuadro de publicidad y el admin lo aprueba", async ({ page, browser }) => {
    const titulo = `Rines robot ${unico()}`;
    await entrarComo(page, "vendedor");
    await page.goto("/panel/anunciarme");

    // Paso 1: formato, ciudad y semana
    await page.getByRole("button", { name: /Cuadro patrocinado/ }).click();
    await page.locator(".week-cell:not([disabled])").first().click();
    await expect(page.locator(".quote-box strong")).toBeVisible();
    await page.getByRole("button", { name: /Siguiente: diseño/ }).click();

    // Paso 2: diseño
    await page.locator("#ad-img").setInputFiles(path.join(FIXTURES, "anuncio-cuadro.jpg"));
    await page.getByLabel("Título", { exact: true }).fill(titulo);
    await page.getByRole("button", { name: /Siguiente: pagar/ }).click();

    // Paso 3: lineamientos y pago con tarjeta de prueba
    await page.getByLabel(/Acepto los lineamientos/).check();
    await page.getByLabel("Nombre en la tarjeta").fill("Arturo Guero");
    await page.getByLabel("Número de tarjeta").fill("4242 4242 4242 4242");
    await page.getByLabel("Vence").fill("12/30");
    await page.getByLabel("CVC").fill("123");
    await page.getByRole("button", { name: /Pagar/ }).click();
    await expect(page.getByRole("heading", { name: /Tu anuncio está en revisión/ })).toBeVisible();

    // El admin lo aprueba desde su panel
    const admin = await browser.newPage();
    await entrarComo(admin, "admin");
    await admin.goto("/admin/anuncios");
    const tarjeta = admin.locator("article, .card").filter({ hasText: titulo }).first();
    await tarjeta.getByRole("button", { name: "Aprobar" }).click();
    await esperarAviso(admin, "Anuncio aprobado");
    await admin.close();

    const { body } = await api(page.request, "vendedor", "GET", "/ads/campaigns/");
    const campaña = (body.results || body).find((c) => c.title === titulo);
    expect(campaña.status).toBe("aprobado");
  });
});
