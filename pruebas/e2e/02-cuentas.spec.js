/**
 * Crear cuenta e iniciar sesión con el formulario.
 */
const { test, expect, comoVisitante, unico } = require("./ayudantes");

test.describe("Cuentas", () => {
  test.beforeEach(async ({ page }) => {
    await comoVisitante(page);
  });

  test("Un usuario nuevo crea su cuenta aceptando los Términos @celular", async ({ page }) => {
    const usuario = `robot_${unico()}`;
    await page.goto("/registro");
    await page.getByLabel("Nombre de usuario").fill(usuario);
    await page.getByLabel("Correo electrónico").fill(`${usuario}@pruebas.mx`);
    await page.getByLabel("Contraseña", { exact: true }).fill("Robot.Prueba.2026");
    await page.getByLabel("Confirma tu contraseña").fill("Robot.Prueba.2026");
    const crear = page.getByRole("button", { name: "Crear cuenta" });
    await expect(crear, "No debe dejar crear la cuenta sin aceptar los Términos").toBeDisabled();
    await page.getByLabel(/He leído y acepto/).check();
    await crear.click();
    await expect(page).not.toHaveURL(/registro/);
    await page.goto("/panel");
    await expect(page.getByRole("heading", { name: new RegExp(`Hola, ${usuario}`) })).toBeVisible();
  });

  test("Iniciar sesión con usuario y contraseña", async ({ page }) => {
    await page.goto("/login");
    await page.getByLabel("Usuario o correo").fill("comprador");
    await page.getByLabel("Contraseña", { exact: true }).fill("contraseña-equivocada");
    await page.getByRole("button", { name: "Iniciar sesión" }).click();
    await expect(page.locator(".form-error")).toBeVisible();

    await page.getByLabel("Contraseña", { exact: true }).fill("Demo12345!");
    await page.getByRole("button", { name: "Iniciar sesión" }).click();
    await expect(page.locator(".user-name")).toHaveText("comprador");
  });

  test("Las páginas privadas piden iniciar sesión", async ({ page }) => {
    await page.goto("/panel/busco");
    await expect(page).toHaveURL(/login/);
  });
});
