# YonkeParts

Marketplace de autopartes nuevas y usadas: vendedores particulares y tiendas (yonkes, talleres) publican piezas; los compradores pagan en línea y recogen con un código QR.

- **Backend:** Django 5 + Django REST Framework + JWT (SimpleJWT), Argon2 para contraseñas.
- **Frontend:** React 18 + Vite + React Router, Poppins y Font Awesome.
- **Mapas:** OpenStreetMap con Leaflet (react-leaflet); búsqueda de direcciones con Nominatim.
- **Despliegue:** Docker Compose (PostgreSQL + Gunicorn + nginx).

Funciones principales: notificaciones en la app y por correo (ticket, estatus, QR y código), alertas de búsqueda,
reporte mensual, «Mi garage» para buscar piezas compatibles, clasificados de autos, catálogo con filtros y vista de mapa, perfiles de tienda y vendedor con calificaciones,
favoritos, contacto directo por WhatsApp o teléfono, Pago protegido opcional con ticket y QR **o código de 6 dígitos**, estadísticas de contactos, carga masiva, planes para
vendedores sin comisión, destacados y publicidad por ciudad (ver [docs/MONETIZACION.md](docs/MONETIZACION.md)) y panel de administración.

---

## Estructura

```
yonkeparts/
├── backend/                 Django (API REST)
│   ├── config/              settings, urls, panel_urls
│   └── apps/
│       ├── common/          permisos por rol, utilidades, paginación
│       ├── accounts/        usuario con roles, login, Google, direcciones, panel de usuarios
│       ├── stores/          tiendas (un usuario puede tener varias)
│       ├── catalog/         categorías, marcas, piezas, fotos, filtros
│       ├── marketing/       banners del home y ofertas
│       ├── orders/          carrito, checkout, pasarela simulada, pedidos, QR y código de entrega
│       ├── reviews/         calificaciones (5 estrellas) y reportes
│       ├── billing/         planes, suscripciones, comisiones, destacados e ingresos
│       ├── legal/           términos, aviso de privacidad, consentimientos y derechos ARCO
│       ├── notifications/   notificaciones, correos HTML, alertas de búsqueda y reportes
│       └── vehicles/        Mi garage y clasificados de autos
├── frontend/                React + Vite
│   └── src/
│       ├── api/             cliente axios con refresh automático de JWT y servicios
│       ├── context/         sesión, carrito y notificaciones
│       ├── components/      tarjeta de pieza, modal, QR, etc.
│       └── pages/           público, panel del vendedor (/panel) y administración (/admin)
└── docker-compose.yml
```

---

## Correr en local (desarrollo)

Necesitas Python 3.12+ y Node 20+.

**1. Backend** (terminal 1):

```bash
cd backend
cp .env.example .env
pip install -r requirements.txt
python manage.py migrate
python manage.py createcachetable   # caché compartida (vistas de anuncios, visitas, límites)
python manage.py seed_demo          # catálogo + usuarios y piezas de prueba
python manage.py runserver
```

`seed_demo` crea cuatro usuarios con la contraseña `Demo12345!`:

| Usuario     | Rol                                         |
|-------------|---------------------------------------------|
| `admin`     | Administrador (superusuario, tienda oficial) |
| `vendedor`  | Usuario con la tienda «Yonke El Güero»       |
| `comprador` | Usuario comprador                            |
| `empleado`  | Empleado y champion de «Yonke El Güero»      |
| `ayudante`  | Empleado que solo atiende pedidos            |
| `moderador` | Moderador (reportes y calificaciones)        |
| `particular`| Vende a su nombre, sin tienda, plan Gratis   |

Si prefieres empezar vacío: `python manage.py seed_catalog` y `python manage.py createsuperuser`.

**2. Frontend** (terminal 2):

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Abre **http://localhost:5173**. Vite reenvía `/api` y `/media` a Django, así que no hay que configurar CORS en desarrollo.

**Pruebas del backend:**

```bash
cd backend
python manage.py test apps
```

Cubren registro y login, publicación con foto, búsqueda con filtros, pago rechazado y aprobado, avance del pedido, QR, entrega, calificación verificada, reportes y cambio de roles.

**Pruebas automáticas en el navegador y de carga** (robots que usan la app y usuarios virtuales, con reporte de éxitos y
fallos): ver [`pruebas/README.md`](pruebas/README.md).

```powershell
cd C:\Proyectos\yonkeparts\pruebas
npm run todo
```

---

## Actualizar una copia que ya tenías

```powershell
cd C:\Proyectos\yonkeparts
git pull
cd C:\Proyectos\yonkeparts\backend
pip install -r requirements.txt
python manage.py migrate
python manage.py createcachetable
python manage.py seed_demo
cd C:\Proyectos\yonkeparts\frontend
npm install
```

Si quieres los datos demo nuevos (ubicaciones en el mapa, plan Pro del vendedor, pieza destacada) desde cero, borra
`backend\db.sqlite3` antes de `migrate`.

---

## Sitio de demostración (Render gratis)

Para enseñar la app con un enlace sin pagar servidor: `render.yaml` + `Dockerfile.demo` levantan
todo en un solo servicio gratis de Render, con datos de demo que se reinician solos y un aviso
con las cuentas de prueba. Pasos en [deploy/demo/LEEME.md](deploy/demo/LEEME.md).

## Despliegue con Docker

```bash
cp backend/.env.example backend/.env
```

Edita `backend/.env`:

- `DJANGO_SECRET_KEY`: una clave nueva (`python -c "import secrets; print(secrets.token_urlsafe(50))"`).
- `DJANGO_ALLOWED_HOSTS`: tu dominio (ej. `yonkeparts.mx,localhost`).
- `CSRF_TRUSTED_ORIGINS` y `FRONTEND_URL`: la URL pública (ej. `https://yonkeparts.mx`). En local con Docker: `http://localhost:8080`.
- Con HTTPS activo: `SECURE_SSL_REDIRECT=True`, `SECURE_COOKIES=True`, `SECURE_HSTS_SECONDS=31536000`.

Crea un `.env` en la raíz para la base de datos:

```
POSTGRES_PASSWORD=una-password-segura
VITE_GOOGLE_CLIENT_ID=
```

Levanta todo:

```bash
docker compose up -d --build
docker compose exec backend python manage.py createsuperuser
```

La app queda en **http://localhost:8080** (nginx sirve React y reenvía `/api`, `/django-admin` y `/static` a Django; las imágenes se sirven desde un volumen compartido).

Docker levanta cinco servicios:

| Servicio | Qué hace |
|---|---|
| `db` | PostgreSQL |
| `backend` | Django con gunicorn (crea la tabla de caché al arrancar) |
| `scheduler` | Tareas programadas sin cron: pedidos sin pagar (cada 10 min), `notifications_daily` (3:00) y reporte mensual (día 1, 9:00) |
| `backup` | Respaldo diario a las 4:00 de la base (`pg_dump`) y de las fotos en `./backups`; conserva 14 días |
| `frontend` | nginx: React, proxy a Django, vista previa al compartir, `sitemap.xml` y `robots.txt` |

**Restaurar un respaldo:**

```bash
docker compose exec -T db pg_restore --clean --if-exists -U yonkeparts -d yonkeparts < backups/db_AAAA-MM-DD_HHMM.dump
docker compose run --rm -v "$PWD/backups:/backups" backend sh -c "tar -xzf /backups/media_AAAA-MM-DD_HHMM.tar.gz -C /app/media"
```

Copia la carpeta `backups` a otro lugar (Google Drive, otro servidor) de vez en cuando: si el servidor se pierde, los respaldos también.

**Antes de abrir el sitio:**

- `python manage.py check --deploy` avisa si los datos legales (`LEGAL_*`) siguen siendo los de ejemplo.
- `SENTRY_DSN`: aviso de errores por correo (sentry.io tiene plan gratis).
- `FRONTEND_URL`: el dominio real; lo usan la vista previa al compartir y el `sitemap.xml`.
- `PROTECTED_PAYMENT_ENABLED`: en producción viene apagado. Actívalo cuando tengas la pasarela real y la revisión fiscal.
- `INVOICING_PROVIDER=facturapi` y `FACTURAPI_KEY` para facturar de verdad.

**Si usas Render, Railway o similar sin disco persistente**, activa `USE_S3=True` y llena las variables `AWS_*` para que las fotos no se pierdan en cada despliegue.

---

## Roles y permisos

| Acción                                              | Usuario | Moderador | Admin |
|-----------------------------------------------------|:-------:|:---------:|:-----:|
| Comprar, vender, crear tiendas, calificar, reportar |    ✓    |     ✓     |   ✓   |
| Ver panel de administración                          |         |     ✓     |   ✓   |
| Resolver reportes, ocultar calificaciones            |         |     ✓     |   ✓   |
| Cambiar roles, verificar usuarios/tiendas, suspender |         |           |   ✓   |
| Banners del home                                    |         |           |   ✓   |
| Admin de Django (`/django-admin/`)                   |         |           |   ✓   |

- La insignia **Verificado** se otorga a usuarios y tiendas desde el panel.
- La **tienda oficial** (`is_official`) es la tienda del admin. Las ofertas de cualquier vendedor se ponen en el editor de la pieza (descuento y fecha de fin) y salen en la sección «Ofertas» del inicio.
- Un admin no puede quitarse su propio rol ni suspenderse.

---

## Flujo de compra

1. El comprador agrega piezas al carrito (vive en el servidor).
2. **Checkout:** se crea un pedido por cada vendedor/tienda y un solo pago.
3. **Pago:** pasarela de pruebas. El frontend “tokeniza” la tarjeta; el número nunca llega al backend.
4. Pago aprobado → estado **Pagado** y ticket electrónico disponible (imprimible / PDF).
5. El vendedor presiona **Empezar a alistar** → **Alistando pieza**.
6. El vendedor presiona **Marcar como lista** → **Lista para recoger** y aparece el QR del comprador.
7. El vendedor escanea el QR con la cámara del celular → se abre `/panel/entregar/<folio>` → **Entregada**.

El vendedor o el admin pueden cancelar un pedido pagado (reembolso simulado y regreso de stock). El comprador puede cancelar mientras siga en **Pagado**.

Si el comprador no puede mostrar el QR (sin cámara o sin datos), dicta su **código de entrega de 6 dígitos**. El
vendedor lo escribe en el pedido o en *Mis ventas → Entregar con código*. Tras 8 intentos fallidos la entrega se
bloquea y hay que contactar a soporte.

### Tarjetas de prueba

Cualquier fecha futura y cualquier CVC:

| Tarjeta               | Resultado              |
|-----------------------|------------------------|
| `4242 4242 4242 4242` | Aprobada               |
| `4000 0000 0000 0002` | Rechazada por el banco |
| `4000 0000 0000 9995` | Fondos insuficientes   |
| `4000 0000 0000 0069` | Tarjeta vencida        |

Para conectar una pasarela real (Stripe, Mercado Pago, Conekta, OpenPay) sigue las instrucciones en `backend/apps/orders/gateway.py`.

---

## Busco esta pieza

- **Comprador** (`/panel/busco`, o «Pídela» en el inicio y en una búsqueda sin resultados): qué pieza busca, vehículo, detalles, foto y ciudad. Hasta 5 abiertas; duran 15 días.
- Se avisa a hasta 60 vendedores del mismo estado con piezas de esa marca (o categoría), primero los de su ciudad.
- **Vendedor** (`/panel/solicitudes`, «Piden piezas»): ve lo que buscan en su estado o ciudad, filtra por marca y responde «La tengo» con precio, estado, mensaje y su publicación. Ve el nombre de pila y la ciudad del comprador, nunca su teléfono.
- El comprador ve las respuestas ordenadas por precio con WhatsApp y Llamar, y elige «Me quedo con esta» o «Ya la conseguí».
- Plan Gratis: 15 respuestas al mes (`WANTED_FREE_RESPONSES`); Pro y Yonke sin límite.

## Búsqueda

- Sin acentos ni mayúsculas, singular o plural (`balatas` = `balata`, `luces` = `luz`), mientras escribes (`alter` encuentra *alternador*) y números de parte con o sin guiones.
- Sinónimos locales en `backend/apps/catalog/search.py` (mofle/silenciador, calavera/stop, marcha/motor de arranque, cofre/capó, defensa/fascia, clutch/embrague…). Si los cambias: `python manage.py rebuild_search`.
- Lo que coincide en el título sale primero.

## Compartir, Google y app instalable

- Al compartir una pieza, tienda, paquete o auto en WhatsApp o Facebook sale su foto, título y precio: nginx manda a esos robots a `/seo/...` (Django arma la vista previa); las personas reciben la app normal.
- `sitemap.xml` con las páginas públicas y `robots.txt` que excluye el panel, el carrito y la API.
- **App instalable (PWA):** manifest, íconos y service worker (`frontend/public/`). En el panel aparece «Instala YonkeParts»; en el celular, «Tomar foto» abre la cámara directo al publicar.
- Las pantallas se descargan al abrirse: el inicio carga ~98 KB comprimidos de JavaScript en lugar de ~149 KB.

## Facturación (CFDI)

- En *Mi plan y facturas* el vendedor guarda RFC, razón social, régimen y código postal fiscal. Se valida el formato del RFC y que el régimen corresponda a empresa o persona.
- Con «Facturar automáticamente» cada pago (plan, destacado, publicidad) se timbra solo; si no, pide la factura de un pago de los últimos 30 días. Descarga PDF y XML.
- Un reembolso cancela la factura del pago original.
- `INVOICING_PROVIDER=mock` genera facturas de prueba sin validez; `facturapi` timbra de verdad con `FACTURAPI_KEY`.

## Mapas

- Cada dirección se puede ubicar en el mapa: botón *Ubicar dirección* (busca con Nominatim), *Usar mi ubicación*, o clic/arrastre del pin.
- **Tiendas:** el pin se muestra exacto. **Vendedores particulares:** el público ve un punto redondeado a ~1 km, para no exponer su domicilio. La dirección exacta solo aparece en el ticket después de pagar.
- Los mosaicos vienen de `tile.openstreetmap.org`, que está bien para desarrollo y poco tráfico. En producción cambia `VITE_MAP_TILE_URL` a un proveedor con API key.

---

## Notificaciones y correo

- **En la app:** campana con contador en la barra superior y bandeja en `/notificaciones` (filtros por tipo, marcar como leídas).
- **Por correo** (cada usuario elige cuáles en *Notificaciones → Preferencias*):
  - Comprador: compra confirmada con ticket, «alistando», **«lista para recoger» con el QR incrustado y el código de 6 dígitos**, entregado (con invitación a calificar) y cancelaciones.
  - Vendedor: nueva venta con su ganancia neta, entrega confirmada, cancelaciones y aviso de vencimiento del plan.
  - Alertas de búsqueda, novedades de tiendas que sigue y reporte mensual.
- En desarrollo los correos **se imprimen en la terminal de Django**. Para enviarlos de verdad, llena las variables `EMAIL_*` de `backend/.env` con un proveedor SMTP (Brevo, SendGrid, Amazon SES o Gmail con contraseña de aplicación).
- **Alertas:** en el buscador, aplica filtros y toca *Crear alerta*; se administran en *Mi panel → Mis alertas*.

Tareas programadas (cron del servidor o *Programador de tareas* de Windows):

```bash
python manage.py notifications_daily      # diario: plan por vencer y pedidos sin recoger
python manage.py send_monthly_reports     # día 1 de cada mes: resumen del mes anterior
python manage.py expire_pending_orders    # cada 15 min: cancela pedidos sin pagar
```

## Mi garage y autos en venta

- **Mi garage** (`/panel/garage`): el usuario registra sus autos (marca, modelo, año, versión, motor, foto y NIV opcional y privado). En el inicio y en el buscador aparecen como accesos rápidos («Buscar para: El Tsurito»), y si no tiene autos se ofrece agregar uno sin salir de la página. En cada pieza se muestra si parece compatible con sus autos.
- **Autos en venta** (`/autos`): clasificados de autos funcionales, siniestrados o para desarme, con filtros, fotos, mapa y contacto por WhatsApp o teléfono. Son **solo publicidad**: YonkeParts no cobra ni intermedia la compraventa. Límite de anuncios activos por plan: Gratis 1, Pro 5 y Yonke 30. Un auto sin documentos para circular solo se puede anunciar «para desarme».

## Modelo de negocio: anuncios sin comisión

- **Contacto directo** por WhatsApp, Llamar y Cómo llegar en piezas, tiendas y autos. YonkeParts no cobra la venta.
- **Pago protegido opcional** (interruptor general `PROTECTED_PAYMENT_ENABLED`; apagado, todo es contacto directo y desaparecen sus opciones): cada tienda (en *Mis tiendas*) o vendedor particular (en *Mi perfil*) decide si lo acepta. El comprador paga una tarifa fija de 6% (mínimo $25); el vendedor recibe el precio completo.
- **Estadísticas** (`/panel/estadisticas`): vistas, WhatsApp, llamadas y cómo llegar. Gratis ve totales; Pro y Yonke ven la gráfica diaria, las piezas que más clientes atraen y el desglose por tienda. También van en el reporte mensual.
- **Carga masiva** (`/panel/importar`, Pro y Yonke): plantilla CSV, vista previa con errores por fila y publicación de hasta 500 piezas por archivo (CSV o Excel).
- **Publicidad por ciudad:** en *Administración → Publicidad* cada banner puede ser nacional, por estado o por ciudad, con anunciante, vistas y clics.
- Detalle y la investigación en [`docs/MONETIZACION.md`](docs/MONETIZACION.md).

## Inventario al día (ventas por fuera)

- **Vendí por fuera** (ícono 🤝 en *Mis piezas*, *Mis paquetes* y en la pieza): registra una venta cerrada por WhatsApp, teléfono o en el local. Descuenta existencia (los paquetes descuentan cada pieza), marca la pieza como vendida al llegar a 0 y se puede **deshacer durante 48 horas**. Sin costo.
- Si el vendedor indica al comprador (usuario o correo), el comprador ve en *Mis compras* «¿Compraste esto por trato directo?». Si confirma, puede calificar y su reseña sale como **Trato directo confirmado**.
- **Ventas por fuera** (`/panel/ventas-directas`): historial con estado del comprador y botón para deshacer.
- **Recordatorios** (`python manage.py notifications_daily`, una vez al día):
  - pieza con contactos por WhatsApp o teléfono y sin moverse en 3 días → «¿Ya vendiste…?»;
  - pieza sin cambios en 30 días → «¿Sigue disponible?»;
  - sin respuesta en 7 días → se pausa sola (no se borra) y se reactiva con «Sigue disponible».
- *Mis piezas* muestra arriba las piezas por revisar, con «Sigue disponible», «Se vendió» y «Editar».
- *Estadísticas* agrega ventas (por fuera y con Pago protegido) y qué porcentaje de contactos termina en venta.

## Publicidad de vendedores

- **Formatos**: *Banner principal* (carrusel del inicio, 4 lugares por ciudad, 1 por vendedor) y *Cuadro patrocinado* (fila de cuadros, 6 lugares, 2 por vendedor). Se editan en `/django-admin/` → *Formatos de anuncio*.
- **Precio por tráfico** de cada ciudad (visitas por semana al inicio, promedio de 28 días):

  | Nivel | Visitas por semana | Banner | Cuadro |
  |---|---|---|---|
  | Lanzamiento | menos de 1,500 | $149 | $59 |
  | Crecimiento | desde 1,500 | $249 | $89 |
  | Normal | desde 6,000 | $349 | $129 |

  Sube con 7 días de aviso a los anunciantes; lo pagado conserva su precio. Baja si el tráfico cae por debajo del 70 % del umbral. El admin puede fijar el nivel a mano. Detalle en [`docs/MONETIZACION.md`](docs/MONETIZACION.md).
- **Vistas reales:** un anuncio cuenta una vista cuando aparece en pantalla al menos 1 segundo (`POST /api/ads/impressions/`), una vez por persona cada 30 minutos.
- **Ciudades** abiertas a la venta en *Ciudades para anuncios* (al inicio: Ciudad Juárez y Chihuahua).
- **Precio**: cada 4 semanas, 1 gratis; Pro −10 %, Yonke −20 % y 1 semana de cuadro incluida al mes.
- **Vendedor** (`/panel/anunciarme`): formato, ciudad y semanas con lugares libres → imagen, textos y destino (su tienda, pieza o paquete) con vista previa → lineamientos y pago → queda en revisión. En *Mis anuncios* ve estado, motivo de rechazo, corrige o cancela con reembolso y ve vistas, clics y contactos.
- **Admin** (`/admin/anuncios`): aprobar o rechazar con motivo (hay motivos rápidos), calendario de ocupación por ciudad y nivel de precio (tráfico medido, umbrales, fijar a mano).
- **Reglas automáticas** (`notifications_daily`): si un anuncio no se aprueba antes de su primera semana, se reembolsa completo; al terminar, el vendedor recibe sus resultados; y se recalcula el nivel de precio de cada ciudad.
- **Inicio**: el visitante elige su ciudad («Ofertas de …», se guarda en el navegador; si no, se usa su primera dirección). Los anuncios de la semana rotan en orden aleatorio y se marcan como «Anuncio».

## Sonidos

Generados con Web Audio API en `frontend/src/utils/sound.js` (sin archivos de audio): agregar al carrito, pago aprobado o rechazado, notificación nueva, tomar un pedido, entrega confirmada y avisos de éxito o error. Se apagan en *Notificaciones → Preferencias → Sonidos* (se guarda por dispositivo).

## Equipos de tienda

- **Mi equipo** (`/panel/equipo`, dueño): invita por usuario o correo, define el puesto, la especialidad y si es *champion*, y activa privilegios por persona: atender pedidos, asignar pedidos, publicar piezas, cancelar pedidos y ver ganancias. Ves a cada persona con sus pedidos en proceso, completados del mes y totales, y puedes darla de baja o de alta. Al dar de baja, sus pedidos abiertos quedan sin asignar.
- **Donde trabajo** (`/panel/trabajo`, empleado): aceptar o rechazar invitaciones, ver sus tiendas, privilegios y métricas, y salir del equipo. Una persona puede trabajar en varias tiendas.
- **Pedidos de tiendas** (`/panel/pedidos-tienda`): tablero con pestañas *Sin asignar*, *Mis pedidos* y *Todos*. Cualquiera con «Atender pedidos» puede tomar un pedido; el dueño o quien tiene «Asignar pedidos» lo asigna a otra persona. Quien avanza un pedido sin asignar se lo queda.
- **Ganancias:** las ventas con Pago protegido, las estadísticas de la tienda y lo que recibe solo los ven el dueño y quien tiene «Ver ganancias», tanto en el pedido como en el tablero.
- **Piezas:** un empleado con «Publicar piezas» publica a nombre de la tienda; el vendedor es el dueño, la ubicación es la de la tienda y se guarda quién la publicó (`created_by`).
- **Champions:** aparecen en la página pública de la tienda.
- **Notificaciones:** invitación, aceptada o rechazada, baja y alta, cambio de privilegios, pedido asignado y pedido nuevo para todo el equipo que atiende pedidos.
- Lugares por plan (personas distintas en todas tus tiendas): Gratis 1, Pro 3, Yonke 15.

---

## Legal y privacidad

- Páginas: `/terminos`, `/privacidad`, `/privacidad/derechos-arco` y `/cookies` (enlazadas en el pie de página).
- **Registro:** casilla obligatoria (nunca premarcada) para aceptar Términos y Aviso de Privacidad, más una casilla opcional para promociones. Se guarda constancia con versión, fecha, IP y navegador (*Consentimientos* en `/django-admin/`).
- **Versiones:** los documentos están en `/django-admin/` → *Documentos legales*. Al publicar una versión nueva como vigente, cada usuario ve un aviso al entrar y **no puede comprar, publicar ni pagar planes** hasta aceptarla. Quien entra con Google por primera vez ve el mismo aviso.
- **Derechos ARCO:** formulario público con folio y fecha límite de 20 días hábiles; bandeja en *Administración → Solicitudes ARCO*. Al atender una cancelación, el admin puede borrar los datos personales y cerrar la cuenta con un clic (los pedidos se conservan sin datos de contacto).
- **Mi perfil → Privacidad y datos:** activar o retirar promociones, descargar todos sus datos en JSON, ver qué documentos aceptó y el estado de sus solicitudes.
- Los textos usan las variables `LEGAL_*` de `backend/.env`: **llénalas con tu nombre o razón social, domicilio y correos reales antes de publicar.** Los originales están en `backend/apps/legal/content/`.

> Los documentos se redactaron con base en la Ley Federal de Protección de Datos Personales en Posesión de los
> Particulares (DOF 20-03-2025) y la Ley Federal de Protección al Consumidor, pero no sustituyen la revisión de un
> abogado. Antes de operar con dinero real, haz que un abogado los revise con los datos de tu empresa.

---

## Activar el login con Google

1. En [Google Cloud Console](https://console.cloud.google.com/apis/credentials) crea un **ID de cliente de OAuth** tipo *Aplicación web*.
2. En *Orígenes de JavaScript autorizados* agrega `http://localhost:5173` y tu dominio de producción.
3. Pon el mismo Client ID en:
   - `backend/.env` → `GOOGLE_OAUTH_CLIENT_ID=...`
   - `frontend/.env` → `VITE_GOOGLE_CLIENT_ID=...` (en Docker, en el `.env` de la raíz)
4. Reinicia. El botón cambia solo al botón oficial de Google. Mientras no esté configurado, muestra un aviso y la API responde `501`.

Si el correo de Google ya existe en YonkeParts, se vincula a esa cuenta.

---

## Seguridad incluida

- Contraseñas con Argon2 y los validadores de Django (longitud, comunes, numéricas, similitud con el usuario).
- Usuario y correo únicos sin distinguir mayúsculas (restricción en la base de datos).
- Login con usuario **o** correo, mensaje de error genérico y límite de intentos (10/min).
- JWT de 30 min con refresh rotativo y lista negra al cerrar sesión.
- Fotos re-codificadas a WEBP y sin metadatos EXIF (se borra la ubicación GPS de la foto). Solo se aceptan JPG, PNG,
  WebP, GIF y BMP reales (un HTML o SVG renombrado se rechaza) y de máximo 40 megapíxeles (frena imágenes «bomba»).
- Una pieza o un auto pausado por moderación no lo puede reactivar el vendedor; solo un moderador
  («Reactivar la publicación» en Reportes).
- nginx agrega política de contenido (CSP), anti-iframe, `nosniff`, `Permissions-Policy` y oculta su versión; los
  archivos subidos se sirven en modo aislado (`sandbox`). Configuración en `frontend/nginx/seguridad-*.conf`.
- Revisión continua: 28 intentos de ataque automáticos, pruebas de roles y auditoría de dependencias y código
  (`pruebas/`, ver [`pruebas/README.md`](pruebas/README.md)), también en cada cambio que se sube a GitHub.
- La dirección exacta solo se muestra al comprador después de pagar; públicamente solo ciudad y colonia.
- El token del QR se compara en tiempo constante y solo el vendedor puede confirmar la entrega.
- Cabeceras HTTPS/HSTS/cookies seguras cuando `DJANGO_DEBUG=False`.

---

## Endpoints principales

| Método y ruta                                  | Descripción                              |
|------------------------------------------------|------------------------------------------|
| `POST /api/auth/register/` · `login/` · `google/` | Registro e inicio de sesión          |
| `GET/PATCH /api/auth/me/`                      | Perfil                                   |
| `/api/auth/addresses/`                         | Direcciones guardadas                    |
| `GET /api/home/`                               | Banners, destacados, recientes           |
| `GET /api/catalog/meta/`                       | Categorías, marcas, estados, años        |
| `GET/POST /api/parts/`                         | Catálogo con filtros / publicar          |
| `GET /api/parts/mine/`                         | Mis piezas                               |
| `/api/stores/` · `/api/stores/mine/`           | Tiendas                                  |
| `/api/offers/`                                 | Ofertas (desde el editor de la pieza)    |
| `GET /api/config/`                             | Interruptor del Pago protegido y precios fijos |
| `/api/wanted/` · `/api/wanted/inbox/` · `/api/wanted/<id>/respond/` | Busco esta pieza   |
| `/api/billing/fiscal/` · `/api/billing/charges/<id>/invoice/` · `/api/billing/invoices/<id>/<pdf\|xml>/` | Facturación |
| `GET /seo/partes/<id>` · `/sitemap.xml` · `/robots.txt` | Vista previa al compartir y SEO |
| `/api/cart/`                                   | Carrito                                  |
| `POST /api/checkout/` · `/api/checkout/<id>/pay/` | Checkout y pago                       |
| `/api/orders/` · `/api/orders/sales/`          | Compras y ventas                         |
| `POST /api/orders/<folio>/advance/` · `confirm-pickup/` · `cancel/` | Proceso del pedido  |
| `/api/reviews/` · `/api/reports/`              | Calificaciones y reportes                |
| `POST /api/orders/pickup-by-code/`             | Entrega con el código de 6 dígitos       |
| `GET /api/sellers/<usuario>/`                  | Perfil público de vendedor               |
| `GET /api/favorites/` · `POST /api/favorites/toggle/` | Favoritos (tiendas y vendedores)  |
| `GET /api/plans/` · `/api/billing/me/` · `subscribe/` · `cancel/` · `boosts/` | Planes y destacados |
| `GET /api/legal/` · `/api/legal/<terminos|privacidad|cookies>/` | Documentos legales vigentes |
| `POST /api/legal/accept/` · `GET/PATCH /api/legal/me/` · `GET /api/legal/my-data/` | Aceptación, privacidad y exportación de datos |
| `POST /api/legal/arco/`                        | Solicitud de derechos ARCO               |
| `/api/notifications/` · `summary/` · `read/` · `preferences/` | Notificaciones y preferencias de correo |
| `/api/alerts/`                                 | Alertas de búsqueda                      |
| `/api/garage/` · `/api/garage/<id>/primary/`   | Mi garage                                |
| `/api/vehicles/` · `/api/vehicles/mine/` · `/api/vehicles/meta/` | Autos en venta         |
| `/api/team/stores/<slug>/members/` · `dashboard/` | Equipo de la tienda y tablero (dueño)  |
| `PATCH /api/team/members/<id>/`                | Privilegios, champion, alta y baja       |
| `GET /api/team/my-work/` · `POST /api/team/invitations/<id>/respond/` · `/api/team/memberships/<id>/leave/` | Donde trabajo e invitaciones |
| `POST /api/leads/` · `GET /api/leads/stats/` | Registro de contactos y estadísticas |
| `/api/ads/options/` · `availability/?ad_format=&city=` · `quote/` · `campaigns/` | Compra y gestión de anuncios |
| `/api/panel/ads/` · `<id>/review/` · `calendar/` | Revisión de anuncios (admin) |
| `/api/direct-sales/` · `undo/` · `to-confirm/` · `respond/` | Ventas por fuera y confirmación del comprador |
| `POST /api/parts/<id>/still-available/`        | «Sigue disponible»                       |
| `GET/POST /api/parts/import/`                  | Plantilla y carga masiva de piezas       |
| `POST /api/banners/<id>/click/`                | Clic en banner                           |
| `GET /api/orders/team/` · `POST /api/orders/<folio>/assign/` · `GET assignees/` | Pedidos del equipo y asignación |
| `/api/panel/...`                               | Administración (users, stores, reports, reviews, banners, orders, stats, revenue, arco) |

Filtros de `/api/parts/`: `has_location`, `q`, `category`, `make`, `model`, `year`, `condition`, `state`, `city`, `price_min`, `price_max`, `store`, `seller`, `on_offer`, `official`, `ordering`, `page`.
