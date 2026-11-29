/**
 * Ayudantes comunes para los escenarios:
 * - `test` ya trae un «vigilante»: si la página tiene un error de JavaScript o el servidor responde 500,
 *   el escenario falla aunque todo lo demás haya salido bien.
 * - entrarComo(): inicia sesión por la API (rápido) con los usuarios del demo.
 */
const { test: base, expect } = require("@playwright/test");
const path = require("path");

const API = "http://127.0.0.1:8100/api";
const PASSWORD = "Demo12345!";
const FIXTURES = path.join(__dirname, "..", "fixtures");

// Errores que no son de la app (mapas sin internet, extensiones, etc.)
const IGNORAR = [/tile\.openstreetmap|nominatim|fonts\.g|cdnjs|ERR_INTERNET_DISCONNECTED|ERR_NAME_NOT_RESOLVED|favicon/i];

const test = base.extend({
  vigilante: [
    async ({ page }, use, testInfo) => {
      const problemas = [];
      page.on("pageerror", (err) => problemas.push(`Error de JavaScript: ${err.message}`));
      page.on("console", (msg) => {
        if (msg.type() === "error" && !IGNORAR.some((r) => r.test(msg.text()))) {
          // Los 4xx esperados (por ejemplo, contraseña incorrecta) los revisa cada escenario
          // «Failed to load resource: net::…» son fallas de red (sin internet, CDN bloqueado); los 500 se revisan abajo
          if (!/status of 4\d\d|Failed to load resource: net::/.test(msg.text())) problemas.push(`Consola: ${msg.text()}`);
        }
      });
      page.on("response", (res) => {
        if (res.status() >= 500 && !IGNORAR.some((r) => r.test(res.url()))) {
          problemas.push(`El servidor respondió ${res.status()} en ${res.request().method()} ${new URL(res.url()).pathname}`);
        }
      });
      await use(problemas);
      if (problemas.length) {
        await testInfo.attach("problemas", { body: problemas.join("\n"), contentType: "text/plain" });
        throw new Error(`Se detectaron ${problemas.length} problema(s) durante el escenario:\n- ${problemas.slice(0, 5).join("\n- ")}`);
      }
    },
    { auto: true },
  ],
});

/** Tokens de un usuario del demo (admin, vendedor, comprador, empleado) o uno creado en la prueba. */
async function tokensDe(request, usuario, password = PASSWORD) {
  const res = await request.post(`${API}/auth/login/`, { data: { login: usuario, password } });
  expect(res.ok(), `No se pudo iniciar sesión como ${usuario}`).toBeTruthy();
  return (await res.json()).tokens;
}

/** Deja la sesión iniciada en el navegador y oculta avisos de primera visita. */
async function entrarComo(page, usuario, { zona = { state: "Chihuahua", city: "Ciudad Juárez" } } = {}) {
  const tokens = await tokensDe(page.request, usuario);
  await page.goto("/");
  await page.evaluate(
    ([t, z]) => {
      localStorage.setItem("yp_tokens", JSON.stringify(t));
      localStorage.setItem("yp_storage_notice", "1");
      localStorage.setItem("yp_install_dismissed", "1");
      localStorage.setItem("yp_sound", "off");
      if (z) localStorage.setItem("yp_zone", JSON.stringify(z));
    },
    [tokens, zona]
  );
  return tokens;
}

/** Visitante sin sesión, con los avisos de primera visita ya cerrados. */
async function comoVisitante(page, zona = { state: "Chihuahua", city: "Ciudad Juárez" }) {
  await page.goto("/");
  await page.evaluate((z) => {
    localStorage.clear();
    localStorage.setItem("yp_storage_notice", "1");
    localStorage.setItem("yp_sound", "off");
    if (z) localStorage.setItem("yp_zone", JSON.stringify(z));
  }, zona);
}

/** Llamada directa a la API con la sesión de un usuario (para preparar datos o revisar resultados). */
async function api(request, usuario, method, ruta, data) {
  const { access } = await tokensDe(request, usuario);
  const res = await request.fetch(`${API}${ruta}`, { method, data, headers: { Authorization: `Bearer ${access}` } });
  return { status: res.status(), body: await res.json().catch(() => null) };
}

/** Espera el aviso (toast) con ese texto. */
async function esperarAviso(page, texto) {
  await expect(page.locator(".toast").filter({ hasText: texto }).first()).toBeVisible();
}

const unico = () => Date.now().toString(36).slice(-5);

module.exports = { test, expect, API, PASSWORD, FIXTURES, entrarComo, comoVisitante, tokensDe, api, esperarAviso, unico };
