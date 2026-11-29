/**
 * El comprador: «Busco esta pieza» de ida y vuelta con el vendedor, y compra con Pago protegido
 * (tarjeta aprobada y tarjeta rechazada).
 */
const { test, expect, entrarComo, api, esperarAviso, unico } = require("./ayudantes");

/** Pieza activa que acepta Pago protegido (la elige por API para no depender del orden del demo). */
async function piezaConPagoProtegido(request, excluir = []) {
  const res = await request.get("http://127.0.0.1:8100/api/parts/?page_size=50");
  const piezas = (await res.json()).results.filter((p) => p.online_payment && p.stock > 0 && !excluir.includes(p.id));
  expect(piezas.length, "El demo no tiene piezas con Pago protegido").toBeGreaterThan(0);
  return piezas[0];
}

async function pagarCon(page, tarjeta) {
  await page.getByLabel("Nombre en la tarjeta").fill("Comprador Robot");
  await page.getByLabel("Número de tarjeta").fill(tarjeta);
  await page.getByLabel("Vence").fill("12/30");
  await page.getByLabel("CVC").fill("123");
  await page.getByRole("button", { name: /^Pagar/ }).click();
}

test.describe("Comprador", () => {
  test("Busco esta pieza: pide, el yonke responde y el comprador elige @celular", async ({ browser }) => {
    const pieza = `Fascia delantera robot ${unico()}`;

    // 1) El comprador pide la pieza
    const comprador = await browser.newPage();
    await entrarComo(comprador, "comprador");
    await comprador.goto("/panel/busco?nueva");
    await comprador.getByLabel("Pieza", { exact: true }).fill(pieza);
    await comprador.getByLabel("Marca").selectOption({ label: "Nissan" });
    await comprador.getByLabel("Modelo").fill("Tsuru");
    await comprador.getByLabel("Ciudad").fill("Ciudad Juárez");
    await comprador.getByRole("button", { name: "Pedir a los yonkes" }).click();
    await expect(comprador.getByRole("heading", { level: 1, name: pieza })).toBeVisible();
    await expect(comprador.getByText("Esperando respuestas")).toBeVisible();

    // 2) El yonke la ve en «Piden piezas» y responde con precio
    const vendedor = await browser.newPage();
    await entrarComo(vendedor, "vendedor");
    await vendedor.goto("/panel/solicitudes");
    const solicitud = vendedor.locator(".wanted-item").filter({ hasText: pieza });
    await solicitud.getByRole("button", { name: "La tengo" }).click();
    await vendedor.getByLabel("Tu precio").fill("1800");
    await vendedor.getByLabel("Mensaje").fill("Original, sin golpes. Te la aparto hoy.");
    await vendedor.getByRole("button", { name: "Enviar respuesta" }).click();
    await esperarAviso(vendedor, "Respuesta enviada");
    await expect(solicitud.getByText(/Respondiste \$1,800/)).toBeVisible();
    await vendedor.close();

    // 3) El comprador ve la respuesta con WhatsApp y la elige
    await comprador.reload();
    const respuesta = comprador.locator(".response-card").first();
    await expect(respuesta.getByText("$1,800")).toBeVisible();
    await expect(respuesta.getByRole("link", { name: /WhatsApp/ })).toBeVisible();
    await respuesta.getByRole("button", { name: "Me quedo con esta" }).click();
    await esperarAviso(comprador, "Le avisamos al vendedor");
    await expect(respuesta.getByText("La elegiste")).toBeVisible();
    await comprador.close();
  });

  test("Compra con Pago protegido y tarjeta aprobada; el vendedor ve el pedido", async ({ page }) => {
    const pieza = await piezaConPagoProtegido(page.request);
    await entrarComo(page, "comprador");
    await page.goto(`/partes/${pieza.id}`);
    await page.getByRole("button", { name: /Agregar al carrito/ }).click();
    await page.goto("/carrito");
    await page.getByRole("button", { name: "Continuar al pago" }).click();
    await expect(page).toHaveURL(/checkout/);
    await pagarCon(page, "4242 4242 4242 4242");
    await expect(page.getByRole("heading", { name: "¡Pago aprobado!" })).toBeVisible();

    // El vendedor lo tiene en su bandeja de pedidos
    const { body } = await api(page.request, pieza.seller_username || "vendedor", "GET", "/orders/sales/");
    const pedidos = body.results || body;
    expect(pedidos.some((o) => JSON.stringify(o).includes(pieza.title)), "El pedido no llegó al vendedor").toBeTruthy();
  });

  test("Una tarjeta rechazada no cobra y lo dice claro", async ({ page }) => {
    const pieza = await piezaConPagoProtegido(page.request);
    await entrarComo(page, "comprador");
    await page.goto(`/partes/${pieza.id}`);
    await page.getByRole("button", { name: /Agregar al carrito/ }).click();
    await page.goto("/carrito");
    await page.getByRole("button", { name: "Continuar al pago" }).click();
    await pagarCon(page, "4000 0000 0000 0002");
    await expect(page.getByRole("heading", { name: "Pago rechazado" })).toBeVisible();
  });
});
