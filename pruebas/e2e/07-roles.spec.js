/**
 * Roles y permisos: cada quien puede hacer lo suyo y NO lo que no le toca.
 * Usuarios del demo: admin, moderador, vendedor (dueño, plan Pro), empleado (atiende y asigna),
 * ayudante (solo atiende pedidos), particular (sin tienda, plan Gratis) y comprador.
 */
const { test, expect, entrarComo, api, esperarAviso, tokensDe, API } = require("./ayudantes");

/** El comprador paga una pieza de «Yonke El Güero» con Pago protegido y devuelve el folio del pedido. */
async function pedidoPagadoEnLaTienda(request) {
  const res = await request.get(`${API}/parts/?page_size=50`);
  const pieza = (await res.json()).results.find((p) => p.online_payment && p.stock > 0 && p.store?.slug === "yonke-el-guero");
  expect(pieza, "No hay piezas de Yonke El Güero con Pago protegido").toBeTruthy();
  expect((await api(request, "comprador", "POST", "/cart/", { part: pieza.id })).status).toBeLessThan(300);
  const checkout = await api(request, "comprador", "POST", "/checkout/", {});
  expect(checkout.status, JSON.stringify(checkout.body)).toBeLessThan(300);
  const pago = await api(request, "comprador", "POST", `/checkout/${checkout.body.payment.checkout_id}/pay/`, {
    token: "tok_approved", card_last4: "4242", card_brand: "visa", holder_name: "Comprador Robot",
  });
  expect(pago.status, JSON.stringify(pago.body)).toBeLessThan(300);
  const pedidos = await api(request, "comprador", "GET", "/orders/");
  return (pedidos.body.results || pedidos.body).find((o) => o.status === "pagado").code;
}

test.describe("Roles y permisos", () => {
  test("El comprador no entra al panel de administración", async ({ page }) => {
    await entrarComo(page, "comprador");
    await page.goto("/admin");
    await expect(page).not.toHaveURL(/\/admin/);
    for (const ruta of ["/panel/stats/", "/panel/users/", "/panel/revenue/", "/panel/ads/"]) {
      expect((await api(page.request, "comprador", "GET", ruta)).status, `${ruta} debería estar prohibido`).toBe(403);
    }
  });

  test("El moderador revisa reportes pero no ve ingresos ni cambia roles", async ({ page }) => {
    await entrarComo(page, "moderador");
    await page.goto("/admin");
    const menu = page.locator(".side-nav");
    await expect(menu.getByRole("link", { name: "Reportes" })).toBeVisible();
    await expect(menu.getByRole("link", { name: "Calificaciones" })).toBeVisible();
    await expect(menu.getByRole("link", { name: "Ingresos" })).toHaveCount(0);
    await expect(menu.getByRole("link", { name: /Anuncios de vendedores/ })).toHaveCount(0);

    expect((await api(page.request, "moderador", "GET", "/panel/reports/")).status).toBe(200);
    expect((await api(page.request, "moderador", "GET", "/panel/revenue/")).status).toBe(403);
    expect((await api(page.request, "moderador", "GET", "/panel/ads/")).status).toBe(403);
    // Intentar volverse admin o volver admin a otro
    const usuarios = (await api(page.request, "moderador", "GET", "/panel/users/?search=comprador")).body;
    const comprador = (usuarios.results || usuarios).find((u) => u.username === "comprador");
    expect((await api(page.request, "moderador", "PATCH", `/panel/users/${comprador.id}/`, { role: "admin" })).status).toBe(403);
  });

  test("El empleado toma un pedido de la tienda y lo empieza a alistar", async ({ page }) => {
    const folio = await pedidoPagadoEnLaTienda(page.request);
    await entrarComo(page, "empleado");
    await page.goto("/panel/pedidos?vista=tiendas&scope=unassigned");
    const fila = page.locator(".board-row").filter({ hasText: `Folio ${folio}` });
    await fila.getByRole("button", { name: "Tomar" }).click();
    await esperarAviso(page, `Tomaste el pedido ${folio}`);
    await page.goto(`/pedidos/${folio}`);
    await page.getByRole("button", { name: "Empezar a alistar la pieza" }).click();
    await expect(page.getByText(/Alistando/).first()).toBeVisible();
    const pedido = await api(page.request, "empleado", "GET", `/orders/${folio}/`);
    expect(pedido.body.status).toBe("alistando");
    expect(pedido.body.assigned_to_username).toBe("empleado");
  });

  test("El ayudante atiende pedidos pero no cancela, no asigna, no edita piezas ni ve finanzas", async ({ page }) => {
    const folio = await pedidoPagadoEnLaTienda(page.request);
    await entrarComo(page, "ayudante");
    // Ve el pedido, pero sin botón de cancelar
    await page.goto(`/pedidos/${folio}`);
    await expect(page.getByRole("button", { name: /Empezar a alistar/ })).toBeVisible();
    await expect(page.getByRole("button", { name: "Cancelar pedido" })).toHaveCount(0);

    const r = page.request;
    expect((await api(r, "ayudante", "POST", `/orders/${folio}/cancel/`, { reason: "prueba" })).status, "Canceló sin permiso").toBeGreaterThanOrEqual(400);
    const empleados = await api(r, "ayudante", "GET", `/orders/${folio}/assignees/`);
    expect(empleados.status === 403 || (await api(r, "ayudante", "POST", `/orders/${folio}/assign/`, { user: 1 })).status >= 400, "Asignó sin permiso").toBeTruthy();
    const pieza = (await (await r.get(`${API}/parts/?page_size=50`)).json()).results.find((p) => p.store?.slug === "yonke-el-guero");
    expect((await api(r, "ayudante", "PATCH", `/parts/${pieza.id}/`, { price: "1" })).status, "Editó una pieza sin permiso").toBeGreaterThanOrEqual(400);
    const tablero = await api(r, "ayudante", "GET", "/team/stores/yonke-el-guero/dashboard/");
    expect(tablero.status).toBe(200);
    expect(tablero.body.finances, "Vio las finanzas sin permiso").toBeUndefined();
    expect(tablero.body.permissions.finances).toBe(false);
  });

  test("El vendedor particular con plan Gratis tiene sus límites", async ({ page }) => {
    await entrarComo(page, "particular");
    await page.goto("/panel");
    const menu = page.locator(".side-nav");
    await expect(menu.getByRole("link", { name: "Mis piezas" })).toBeVisible();
    await expect(menu.getByRole("link", { name: "Carga masiva" })).toHaveCount(0);
    await expect(menu.getByRole("link", { name: "Mi equipo" })).toHaveCount(0);
    // Carga masiva bloqueada aunque llame la API directo
    const { access } = await tokensDe(page.request, "particular");
    const importar = await page.request.post(`${API}/parts/import/`, {
      headers: { Authorization: `Bearer ${access}` },
      multipart: { file: { name: "piezas.csv", mimeType: "text/csv", buffer: Buffer.from("titulo,precio\nFaro,100\n") } },
    });
    expect(importar.status(), "Importó sin plan").toBe(402);
    // «Busco esta pieza»: le muestra cuántas respuestas le quedan en el mes
    await page.goto("/panel/solicitudes");
    await expect(page.getByText(/Te quedan \d+ de 15 respuestas/)).toBeVisible();
  });

  test("Nadie ve ni edita lo de otro vendedor", async ({ page }) => {
    const r = page.request;
    const pieza = (await (await r.get(`${API}/parts/?page_size=50`)).json()).results.find((p) => p.seller_username === "vendedor");
    expect((await api(r, "particular", "PATCH", `/parts/${pieza.id}/`, { price: "1" })).status).toBeGreaterThanOrEqual(400);
    expect((await api(r, "particular", "DELETE", `/parts/${pieza.id}/`)).status).toBeGreaterThanOrEqual(400);
    expect((await api(r, "comprador", "GET", "/team/stores/yonke-el-guero/dashboard/")).status).toBeGreaterThanOrEqual(400);
    expect((await api(r, "comprador", "GET", "/team/stores/yonke-el-guero/members/")).status).toBeGreaterThanOrEqual(400);
    const precio = (await (await r.get(`${API}/parts/${pieza.id}/`)).json()).price;
    expect(precio, "El precio cambió").toBe(pieza.price);
  });
});
