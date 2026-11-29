/**
 * Pruebas de seguridad: el robot intenta lo que haría un atacante y revisa que el sistema lo impida.
 * Cada prueba dice qué ataque es. Si una falla, hay un hueco de seguridad.
 */
const fs = require("fs");
const path = require("path");
const { test, expect, entrarComo, api, tokensDe, API, FIXTURES, unico } = require("./ayudantes");

/** Sube archivos (multipart) con la sesión de un usuario. */
async function subir(request, usuario, metodo, ruta, campos) {
  const { access } = await tokensDe(request, usuario);
  const res = await request.fetch(`${API}${ruta}`, { method: metodo, headers: { Authorization: `Bearer ${access}` }, multipart: campos });
  return { status: res.status(), body: await res.json().catch(() => null) };
}
const archivo = (nombre, mimeType) => ({ name: nombre, mimeType, buffer: fs.readFileSync(path.join(FIXTURES, nombre)) });

/** Pieza pública de un vendedor del demo. */
async function piezaDe(request, vendedor) {
  const res = await request.get(`${API}/parts/?page_size=50`);
  return (await res.json()).results.find((p) => p.seller_username === vendedor);
}

/** Pedido pagado del comprador (lo crea si no hay). */
async function pedidoDelComprador(request) {
  const res = await request.get(`${API}/parts/?page_size=50`);
  const pieza = (await res.json()).results.find((p) => p.online_payment && p.stock > 0);
  await api(request, "comprador", "POST", "/cart/", { part: pieza.id });
  const checkout = await api(request, "comprador", "POST", "/checkout/", {});
  await api(request, "comprador", "POST", `/checkout/${checkout.body.payment.checkout_id}/pay/`, { token: "tok_approved", card_last4: "4242" });
  const pedidos = await api(request, "comprador", "GET", "/orders/");
  return (pedidos.body.results || pedidos.body)[0].code;
}

// ---------------------------------------------------------------------------
test.describe("Seguridad · Cuentas y permisos", () => {
  test("Ataque: hacerse administrador editando su propio perfil", async ({ request }) => {
    const res = await api(request, "comprador", "PATCH", "/auth/me/", { role: "admin", is_verified: true, is_staff: true, is_superuser: true });
    expect(res.status).toBeLessThan(500);
    const yo = (await api(request, "comprador", "GET", "/auth/me/")).body;
    expect([yo.role, yo.is_verified, yo.is_admin], "¡Se subió de rol!").toEqual(["user", false, false]);
  });

  test("Ataque: registrarse directamente como administrador", async ({ request }) => {
    const usuario = `hacker_${unico()}`;
    const res = await request.post(`${API}/auth/register/`, {
      data: { username: usuario, email: `${usuario}@x.mx`, password: "Hacker.2026.xx", password2: "Hacker.2026.xx", accept_terms: true,
              role: "admin", is_verified: true, is_staff: true, is_superuser: true },
    });
    expect(res.status()).toBe(201);
    const { tokens } = await res.json();
    const yo = await (await request.get(`${API}/auth/me/`, { headers: { Authorization: `Bearer ${tokens.access}` } })).json();
    expect([yo.role, yo.is_verified, yo.is_admin], "¡Se registró con privilegios!").toEqual(["user", false, false]);
  });

  test("Ataque: usar un token alterado o falso", async ({ request }) => {
    const { access } = await tokensDe(request, "comprador");
    const [cabecera, datos, firma] = access.split(".");
    // Cambiar el contenido (rol admin y otro usuario) sin poder firmarlo
    const payload = JSON.parse(Buffer.from(datos, "base64url").toString());
    const alterado = Buffer.from(JSON.stringify({ ...payload, user_id: 1, role: "admin" })).toString("base64url");
    // Token «sin firma» (alg: none)
    const sinFirma = `${Buffer.from(JSON.stringify({ alg: "none", typ: "JWT" })).toString("base64url")}.${alterado}.`;
    for (const token of [`${cabecera}.${alterado}.${firma}`, sinFirma, "basura.total.aqui", ""]) {
      const res = await request.get(`${API}/auth/me/`, { headers: { Authorization: `Bearer ${token}` } });
      expect(res.status(), `Aceptó el token: ${token.slice(0, 30)}…`).toBe(401);
    }
  });

  test("Ataque: entrar a pantallas privadas sin iniciar sesión", async ({ request }) => {
    const rutas = ["/auth/me/", "/cart/", "/orders/", "/orders/sales/", "/wanted/", "/billing/me/", "/billing/fiscal/", "/parts/mine/",
      "/ads/campaigns/", "/panel/stats/", "/panel/users/", "/direct-sales/", "/team/my-work/", "/notifications/summary/"];
    for (const ruta of rutas) {
      const res = await request.get(`${API}${ruta}`);
      expect(res.status(), `${ruta} respondió sin sesión`).toBe(401);
    }
  });

  test("Ataque: entrar al administrador de Django con una cuenta normal", async ({ page }) => {
    await page.goto("http://127.0.0.1:8100/django-admin/login/");
    await page.locator("#id_username").fill("comprador");
    await page.locator("#id_password").fill("Demo12345!");
    await page.locator('input[type="submit"]').click();
    await expect(page.locator(".errornote")).toBeVisible();
    await page.goto("http://127.0.0.1:8100/django-admin/accounts/user/");
    await expect(page).toHaveURL(/login/);
  });

  test("Ataque: averiguar si un usuario existe por el mensaje de error", async ({ request }) => {
    const existe = await request.post(`${API}/auth/login/`, { data: { login: "vendedor", password: "noesesta123" } });
    const noExiste = await request.post(`${API}/auth/login/`, { data: { login: `nadie_${unico()}`, password: "noesesta123" } });
    expect(existe.status()).toBe(noExiste.status());
    expect((await existe.json()).detail).toBe((await noExiste.json()).detail);
  });
});

// ---------------------------------------------------------------------------
test.describe("Seguridad · Datos de otros usuarios", () => {
  test("Ataque: ver el pedido de otra persona", async ({ request }) => {
    const folio = await pedidoDelComprador(request);
    for (const usuario of ["particular", "ayudante"]) {
      // El ayudante sí trabaja en una tienda, pero el pedido puede ser de otra
      const res = await api(request, usuario, "GET", `/orders/${folio}/`);
      if (usuario === "particular") expect(res.status, "El particular vio un pedido ajeno").toBe(404);
    }
    expect((await api(request, "particular", "POST", `/orders/${folio}/cancel/`, { reason: "x" })).status).toBeGreaterThanOrEqual(400);
  });

  test("Ataque: ver o cerrar la solicitud «Busco esta pieza» de otro", async ({ request }) => {
    const mias = (await api(request, "comprador", "GET", "/wanted/")).body;
    const id = mias[0].id;
    expect((await api(request, "particular", "GET", `/wanted/${id}/`)).status).toBe(404);
    expect((await api(request, "particular", "POST", `/wanted/${id}/close/`, { found: true })).status).toBe(404);
    expect((await api(request, "comprador", "GET", `/wanted/${id}/`)).body.status).toBe(mias[0].status);
  });

  test("Ataque: leer o borrar direcciones de otro usuario", async ({ request }) => {
    const ajenas = (await api(request, "vendedor", "GET", "/auth/addresses/")).body;
    const id = (ajenas.results || ajenas)[0].id;
    expect((await api(request, "comprador", "GET", `/auth/addresses/${id}/`)).status).toBe(404);
    expect((await api(request, "comprador", "DELETE", `/auth/addresses/${id}/`)).status).toBe(404);
    const mias = (await api(request, "comprador", "GET", "/auth/addresses/")).body;
    expect((mias.results || mias).some((a) => a.id === id), "Vio direcciones ajenas en su lista").toBeFalsy();
  });

  test("Ataque: descargar facturas o ver datos fiscales de otro", async ({ request }) => {
    for (let id = 1; id <= 5; id++) {
      for (const tipo of ["pdf", "xml"]) {
        expect((await api(request, "comprador", "GET", `/billing/invoices/${id}/${tipo}/`)).status).toBeGreaterThanOrEqual(400);
      }
    }
    await api(request, "vendedor", "PUT", "/billing/fiscal/", { rfc: "GUEA800101AB1", legal_name: "Arturo Guero", tax_regime: "626", zip_code: "32599" });
    expect((await api(request, "comprador", "GET", "/billing/fiscal/")).body?.rfc).not.toBe("GUEA800101AB1");
  });

  test("Ataque: ver, cancelar o aprobar el anuncio de otro vendedor", async ({ request }) => {
    const campañas = (await api(request, "vendedor", "GET", "/ads/campaigns/")).body;
    const id = (campañas.results || campañas)[0].id;
    expect((await api(request, "particular", "GET", `/ads/campaigns/${id}/`)).status).toBe(404);
    expect((await api(request, "particular", "POST", `/ads/campaigns/${id}/cancel/`)).status).toBe(404);
    expect((await api(request, "vendedor", "POST", `/panel/ads/${id}/review/`, { approve: true })).status, "Se aprobó su propio anuncio").toBe(403);
  });

  test("Ataque: editar, borrar o destacar la pieza de otro", async ({ request }) => {
    const pieza = await piezaDe(request, "vendedor");
    expect((await api(request, "particular", "PATCH", `/parts/${pieza.id}/`, { price: "1", title: "Hackeada" })).status).toBeGreaterThanOrEqual(400);
    expect((await api(request, "particular", "DELETE", `/parts/${pieza.id}/`)).status).toBeGreaterThanOrEqual(400);
    expect((await api(request, "particular", "POST", "/billing/boosts/", { part: pieza.id, token: "tok_approved", card_last4: "4242" })).status).toBeGreaterThanOrEqual(400);
    const despues = await (await request.get(`${API}/parts/${pieza.id}/`)).json();
    expect([despues.title, despues.price]).toEqual([pieza.title, pieza.price]);
  });

  test("Ataque: deshacer la venta por fuera de otro vendedor", async ({ request }) => {
    const ventas = (await api(request, "vendedor", "GET", "/direct-sales/")).body;
    const id = (ventas.results || ventas)[0]?.id;
    test.skip(!id, "El demo no tiene ventas por fuera");
    expect((await api(request, "particular", "POST", `/direct-sales/${id}/undo/`)).status).toBeGreaterThanOrEqual(400);
  });
});

// ---------------------------------------------------------------------------
test.describe("Seguridad · Dinero", () => {
  test("Ataque: mandar un precio falso o cantidades raras al carrito", async ({ request }) => {
    const pieza = (await (await request.get(`${API}/parts/?page_size=50`)).json()).results.find((p) => p.online_payment && p.stock > 0);
    await api(request, "particular", "POST", "/cart/", { part: pieza.id, quantity: 1, price: "1.00", unit_price: "1.00", total: "1.00" });
    const carrito = (await api(request, "particular", "GET", "/cart/")).body;
    const renglon = carrito.items.find((i) => (i.part?.id ?? i.part) === pieza.id);
    expect(Number(renglon.unit_price ?? renglon.price ?? renglon.part?.final_price), "El carrito aceptó un precio inventado").toBeGreaterThan(1);
    for (const cantidad of [-1, 0, 99999, "abc"]) {
      const res = await api(request, "particular", "PATCH", `/cart/items/${renglon.id}/`, { quantity: cantidad });
      expect(res.status, `Cantidad ${cantidad} → ${res.status}`).toBeLessThan(500);
    }
    const final = (await api(request, "particular", "GET", "/cart/")).body;
    for (const i of final.items) {
      expect(i.quantity, "Quedó una cantidad inválida").toBeGreaterThanOrEqual(1);
      expect(i.quantity, "Quedó más cantidad que existencia").toBeLessThanOrEqual(pieza.stock);
    }
  });

  test("Ataque: pagar el checkout de otra persona o pagar con tarjeta rechazada", async ({ request }) => {
    const pieza = (await (await request.get(`${API}/parts/?page_size=50`)).json()).results.find((p) => p.online_payment && p.stock > 0);
    await api(request, "comprador", "POST", "/cart/", { part: pieza.id });
    const checkout = (await api(request, "comprador", "POST", "/checkout/", {})).body.payment.checkout_id;
    expect((await api(request, "particular", "GET", `/checkout/${checkout}/`)).status).toBe(404);
    expect((await api(request, "particular", "POST", `/checkout/${checkout}/pay/`, { token: "tok_approved", card_last4: "4242" })).status).toBeGreaterThanOrEqual(400);
    const rechazada = await api(request, "comprador", "POST", `/checkout/${checkout}/pay/`, { token: "tok_declined", card_last4: "0002" });
    expect(rechazada.status).toBe(402);
    expect((await api(request, "comprador", "GET", `/checkout/${checkout}/`)).body.payment.status).not.toBe("aprobado");
  });

  test("Ataque: subirse de plan o destacar sin pagar", async ({ request }) => {
    const plan = await api(request, "particular", "POST", "/billing/subscribe/", { plan: "yonke", token: "tok_declined", card_last4: "0002" });
    expect(plan.status).toBeGreaterThanOrEqual(400);
    expect((await api(request, "particular", "GET", "/auth/me/")).body.plan.code).toBe("gratis");
    const mia = (await api(request, "particular", "GET", "/parts/mine/")).body;
    const pieza = (mia.results || mia)[0];
    const destacar = await api(request, "particular", "POST", "/billing/boosts/", { part: pieza.id, token: "tok_declined", card_last4: "0002" });
    expect(destacar.status).toBeGreaterThanOrEqual(400);
    expect((await (await request.get(`${API}/parts/${pieza.id}/`)).json()).is_boosted).toBeFalsy();
  });

  test("Ataque: comprar publicidad gratis, aprobada o en semanas pasadas", async ({ request }) => {
    const opciones = (await api(request, "particular", "GET", "/ads/options/")).body;
    const ciudad = opciones.cities[0].id;
    const base = {
      format: "cuadro", city: String(ciudad), title: "Anuncio pirata", accept_guidelines: "true", target_type: "part",
      image: archivo("anuncio-cuadro.jpg", "image/jpeg"), card_last4: "4242",
    };
    // Semana pasada y semana dentro de un año
    for (const semana of ["2020-01-06", "2099-01-05"]) {
      const res = await subir(request, "particular", "POST", "/ads/campaigns/", { ...base, weeks: semana, token: "tok_approved" });
      expect(res.status, `Aceptó la semana ${semana}`).toBe(400);
    }
    // Con tarjeta rechazada pero diciendo que ya está aprobado y que cuesta 0
    const semana = opciones.weeks?.[0]?.week_start || opciones.sellable_weeks?.[0];
    const res = await subir(request, "particular", "POST", "/ads/campaigns/", { ...base, weeks: semana || "", token: "tok_declined", status: "aprobado", total: "0" });
    expect(res.status, "Se creó un anuncio sin pagar").toBeGreaterThanOrEqual(400);
  });
});

// ---------------------------------------------------------------------------
test.describe("Seguridad · Inyección de código", () => {
  const XSS_TITULO = `Faro <img src=x onerror="window.__hackeado=1"> ${unico()}`;
  const XSS_DESC = `<script>window.__hackeado=1</script><a href="javascript:window.__hackeado=1">clic</a>`;

  test("Ataque: meter código (XSS) en el título y la descripción de una pieza", async ({ page }) => {
    const r = page.request;
    const meta = await (await r.get(`${API}/catalog/meta/`)).json();
    const direcciones = (await api(r, "particular", "GET", "/auth/addresses/")).body;
    const creada = await api(r, "particular", "POST", "/parts/", {
      title: XSS_TITULO, description: XSS_DESC, category: meta.categories[0].id, price: "500", stock: 1,
      address: (direcciones.results || direcciones)[0].id, condition: "usado",
    });
    expect(creada.status, JSON.stringify(creada.body)).toBe(201);
    const id = creada.body.id;

    // Lo ve un visitante en el detalle y en la búsqueda: el código no debe ejecutarse
    await page.goto(`/partes/${id}`);
    await expect(page.getByRole("heading", { level: 1 })).toContainText("<img");
    await page.goto(`/buscar?q=faro`);
    await page.waitForLoadState("networkidle");
    expect(await page.evaluate(() => window.__hackeado), "¡Se ejecutó código inyectado!").toBeUndefined();
    expect(await page.locator('img[src="x"]').count(), "Se insertó una etiqueta <img> del atacante").toBe(0);

    // Y en la vista previa para WhatsApp el HTML sale escapado
    const html = await (await r.get(`http://127.0.0.1:8100/seo/partes/${id}`)).text();
    expect(html).not.toContain("<img src=x");
    expect(html).toContain("&lt;img");
  });

  test("Ataque: meter código en una solicitud «Busco esta pieza» que ve el vendedor", async ({ page }) => {
    await api(page.request, "comprador", "POST", "/wanted/", { title: `Marcha <svg onload="window.__hackeado=1"> ${unico()}`, details: XSS_DESC, state: "Chihuahua", city: "Ciudad Juárez" });
    await entrarComo(page, "vendedor");
    await page.goto("/panel/solicitudes");
    await page.waitForLoadState("networkidle");
    expect(await page.evaluate(() => window.__hackeado)).toBeUndefined();
    expect(await page.locator(".wanted-item svg").count()).toBe(0);
  });

  test("Ataque: inyección SQL en la búsqueda, filtros y orden", async ({ request }) => {
    const intentos = ["' OR 1=1 --", "\" OR \"\"=\"", "1; DROP TABLE catalog_part; --", "' UNION SELECT password FROM accounts_user --", "%' AND 1=1 AND '%'='"];
    const normal = (await (await request.get(`${API}/parts/?page_size=1`)).json()).count;
    for (const q of intentos) {
      const res = await request.get(`${API}/parts/?q=${encodeURIComponent(q)}`);
      expect(res.status(), `«${q}» rompió la búsqueda`).toBe(200);
      expect((await res.json()).count, `«${q}» devolvió todo el catálogo`).toBeLessThan(normal);
    }
    for (const filtro of ["ordering=seller__password", "ordering=-seller__email", "make=1%20OR%201=1", "price_min=abc", "year=--1", "page=-1", "page_size=100000"]) {
      const res = await request.get(`${API}/parts/?${filtro}`);
      expect(res.status(), `${filtro} causó error del servidor`).toBeLessThan(500);
      expect(await res.text(), `${filtro} filtró datos sensibles`).not.toMatch(/pbkdf2_sha256|@yonkeparts\.mx/);
    }
    expect((await (await request.get(`${API}/parts/?page_size=1`)).json()).count, "¡Se borró algo!").toBe(normal);
  });

  test("Ataque: salirse de la carpeta para leer archivos del servidor", async ({ request }) => {
    for (const ruta of [
      `${API}/billing/invoices/1/..%2F..%2F..%2Fetc%2Fpasswd/`, `${API}/billing/invoices/1/pdf%00.txt/`,
      "http://127.0.0.1:8100/media/../config/settings.py", "http://127.0.0.1:8100/media/..%2F.env", "http://127.0.0.1:8100/media/%2e%2e/manage.py",
    ]) {
      const res = await request.get(ruta, { headers: { Authorization: `Bearer ${(await tokensDe(request, "comprador")).access}` } });
      expect(res.status(), `${ruta} → ${res.status()}`).toBeGreaterThanOrEqual(400);
      expect(await res.text(), "Se leyó un archivo del servidor").not.toMatch(/SECRET_KEY\s*=\s*["']|root:x:0:0|DATABASE_URL=|def get_wsgi_application|from pathlib import Path/);
    }
  });
});

// ---------------------------------------------------------------------------
test.describe("Seguridad · Archivos subidos", () => {
  const destinos = [
    ["foto de perfil", "PATCH", "/auth/me/", "avatar"],
    ["foto de «Busco esta pieza»", "POST", "/wanted/", "image"],
    ["foto de pieza", "POST", "/parts/", "uploaded_images"],
  ];

  for (const [nombre, metodo, ruta, campo] of destinos) {
    test(`Ataque: subir archivos que no son imagen como ${nombre}`, async ({ request }) => {
      const extra = ruta === "/wanted/" ? { title: "Pieza de prueba", state: "Chihuahua", city: "Ciudad Juárez" } : {};
      for (const [archivoMalo, tipo] of [["falsa.jpg", "image/jpeg"], ["script.svg", "image/svg+xml"]]) {
        const res = await subir(request, "particular", metodo, ruta, { ...extra, [campo]: archivo(archivoMalo, tipo) });
        expect(res.status, `${archivoMalo} → ${res.status}`).toBe(400);
      }
    });
  }

  test("Ataque: imagen «bomba» que pesa poco pero llena la memoria del servidor", async ({ request }) => {
    const inicio = Date.now();
    const res = await subir(request, "particular", "PATCH", "/auth/me/", { avatar: archivo("bomba.png", "image/png") });
    expect(res.status, "El servidor procesó la imagen bomba").toBe(400);
    expect(Date.now() - inicio, "Tardó demasiado: la intentó abrir").toBeLessThan(5000);
  });
});

// ---------------------------------------------------------------------------
test.describe("Seguridad · Fugas de información y moderación", () => {
  test("Ataque: sacar correos, teléfonos o domicilios de las respuestas públicas", async ({ request }) => {
    // Correos de cuentas, hashes de contraseña y el domicilio exacto del vendedor particular: calle, código postal y
    // coordenadas exactas. La colonia sí se muestra a propósito, y las tiendas sí publican su dirección.
    const sensibles = /[a-z]+@yonkeparts\.mx|pbkdf2|Calle Ejemplo 88|32600|31\.7001|-106\.4305|"password"/;
    const pieza = await piezaDe(request, "particular");
    for (const ruta of [`/parts/${pieza.id}/`, "/parts/?page_size=50", "/stores/", "/stores/yonke-el-guero/", "/sellers/particular/", "/home/"]) {
      const texto = await (await request.get(`${API}${ruta}`)).text();
      expect(texto, `${ruta} expone datos privados`).not.toMatch(sensibles);
    }
    // El vendedor no ve el contacto del comprador en «Piden piezas»
    const bandeja = JSON.stringify((await api(request, "vendedor", "GET", "/wanted/inbox/")).body);
    expect(bandeja).not.toMatch(/comprador@|"phone"|"whatsapp"|"email"/);
  });

  test("Ataque: el vendedor reactiva solo una pieza que el moderador pausó", async ({ request }) => {
    const pieza = await piezaDe(request, "particular");
    await api(request, "comprador", "POST", "/reports/", { target_type: "part", part: pieza.id, reason: "fraude", description: "Prueba automática" });
    const reportes = (await api(request, "moderador", "GET", "/panel/reports/")).body;
    const reporte = (reportes.results || reportes).find((x) => x.part === pieza.id);
    expect((await api(request, "moderador", "POST", `/panel/reports/${reporte.id}/resolve/`, { status: "resuelto", action: "pause_part" })).status).toBe(200);
    const intento = await api(request, "particular", "PATCH", `/parts/${pieza.id}/`, { status: "activa" });
    const estado = (await api(request, "particular", "GET", `/parts/${pieza.id}/`)).body.status;
    expect(estado, `El vendedor reactivó la pieza pausada por moderación (respondió ${intento.status})`).toBe("pausada");
  });

  test("Ataque: el vendedor reactiva solo un auto que el moderador pausó", async ({ request }) => {
    const autos = (await (await request.get(`${API}/vehicles/?page_size=20`)).json());
    const auto = (autos.results || autos)[0];
    test.skip(!auto, "El demo no tiene autos en venta");
    await api(request, "comprador", "POST", "/reports/", { target_type: "vehicle", vehicle: auto.id, reason: "fraude", description: "Prueba automática" });
    const reportes = (await api(request, "moderador", "GET", "/panel/reports/")).body;
    const reporte = (reportes.results || reportes).find((x) => x.vehicle === auto.id);
    expect((await api(request, "moderador", "POST", `/panel/reports/${reporte.id}/resolve/`, { status: "resuelto", action: "pause_vehicle" })).status).toBe(200);
    await api(request, auto.seller_username, "PATCH", `/vehicles/${auto.id}/`, { status: "activa" });
    const despues = await api(request, auto.seller_username, "GET", `/vehicles/${auto.id}/`);
    expect(despues.body.status, "El vendedor reactivó el auto pausado por moderación").toBe("pausada");
  });
});
