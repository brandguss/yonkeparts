/**
 * Detalles que solo existen en el celular.
 */
const { test, expect, entrarComo } = require("./ayudantes");

test.describe("Celular", () => {
  test("Al publicar aparece «Tomar foto» con la cámara @solo-celular", async ({ page }) => {
    await entrarComo(page, "vendedor");
    await page.goto("/panel/publicar");
    const camara = page.getByText("Tomar foto");
    await expect(camara).toBeVisible();
    await expect(page.locator('input[type="file"][capture="environment"]')).toHaveCount(1);
  });

  test("El menú del panel es una fila deslizable y no desborda la pantalla @solo-celular", async ({ page }) => {
    await entrarComo(page, "vendedor");
    await page.goto("/panel");
    await expect(page.locator(".side-nav a").first()).toBeVisible();
    const desborde = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(desborde, "El panel se desborda a lo ancho").toBeLessThanOrEqual(1);
  });
});
