# Monetización de YonkeParts

## Decisión (v3, noviembre 2026): plataforma de anuncios sin comisión

YonkeParts deja de cobrar comisión por venta. El negocio es darle **clientes** al vendedor y cobrar por las herramientas que Facebook Marketplace no tiene.

| Fuente de ingreso | Quién paga | Cómo |
|---|---|---|
| **Planes Pro y Yonke** (principal) | Vendedor | Mensualidad por capacidad, estadísticas, equipo y carga masiva |
| **Destacados** | Vendedor | $29 por 7 días, o incluidos en el plan |
| **Publicidad por ciudad** | Vendedores (autoservicio) y anunciantes externos (los carga el admin) | Banner del carrusel y cuadros patrocinados por semana; **el precio sube con el tráfico de la ciudad** |
| **Tarifa de Pago protegido** (opcional, fija) | Comprador que lo elige | 6% del total, mínimo $25 |

El vendedor **recibe el precio completo** de sus piezas, venda por WhatsApp o con Pago protegido.

## Investigación

### Competencia

| Plataforma | Cómo cobra |
|---|---|
| Facebook Marketplace | Gratis para venta local; Facebook no procesa el pago ni la entrega en esos tratos. Solo cobra cuando el vendedor activa envío con pago en la plataforma (5% en México según Tiendanube; 10% en la versión con envíos). |
| Mercado Libre | Comisión de 8%–16% (Clásica) o 12.5%–20.5% (Premium), más cargo fijo por unidad. |
| Coppel / Amazon / ClaroShop | Suscripción ($300–$600 al mes) más comisión, o 14% por venta. |
| Tiendanube | $0 / $149 / $374 al mes; tienda propia, sin tráfico incluido. |

**Conclusión:** en la venta local entre particulares y yonkes, el estándar del mercado es **no cobrar la venta**. Cobrar comisión empuja al trato por fuera; el valor que sí se puede cobrar está en la audiencia y en las herramientas.

### Costos de cobrar en la app

- Mercado Pago Link: alrededor de **3.49% + $4 + IVA** por cobro (referencia 2026). En una pieza de $300 eso es ~$17, casi 6%.
- Con el ticket promedio de autopartes (~$690), 5% con mínimo $19 dejaba centavos después de la pasarela. Por eso la tarifa es **6% con mínimo de $25**: en $690 cobra $41.40 contra ~$32 de pasarela, y en piezas caras deja más margen. Es **fija**: no depende del tráfico.

### Fiscal

- Las plataformas que **cobran el precio por cuenta del vendedor** quedan en el régimen de intermediación: deben retener ISR (2.5% en enajenación de bienes desde 2026 para personas físicas) e IVA, emitir CFDI de retenciones y presentar declaraciones informativas.
- La Prodecon publicó criterios de que **no procede retener** a personas físicas que venden bienes muebles **usados** sin actividad empresarial.
- En el **contacto directo** YonkeParts no cobra ni entrega dinero, así que esa carga no aplica a esas ventas. Solo aplica a los pedidos con Pago protegido.
- **Antes de cobrar dinero real, revisar con un contador** cómo aplicar retenciones a los pedidos con Pago protegido y qué datos fiscales pedir (RFC).

## Publicidad de vendedores (autoservicio)

| Formato | Lanzamiento | Crecimiento | Normal | Lugares por semana | Máx. por vendedor |
|---|---|---|---|---|---|
| Banner principal | $149 | $249 | $349 | 4 | 1 |
| Cuadro patrocinado | $59 | $89 | $129 | 6 | 2 |

### Precio por tráfico

Al arrancar una ciudad no hay tráfico que justifique el precio completo, así que la publicidad se cobra según lo que el inicio realmente recibe:

| Nivel | Visitas por semana al inicio de la ciudad |
|---|---|
| Lanzamiento | menos de 1,500 |
| Crecimiento | desde 1,500 |
| Normal | desde 6,000 |

- **Visitas** = personas distintas al día que abren el inicio con esa ciudad elegida (hash diario, sin IP; se ignoran bots y administradores), promedio por semana de los últimos 28 días (`ads.CityVisit`).
- **Por qué 6,000:** el carrusel rota 4 banners y cada visita ve ~2; con 6,000 visitas cada banner suma ~3,000 vistas a la semana. A $349 eso es ~$116 por cada mil vistas: más caro que Facebook ($36–$63), pero con gente que ya está buscando piezas en su ciudad.
- **Sube** cuando el promedio pasa el umbral con al menos 14 días de datos. Se avisa a quienes se anunciaron en la ciudad en los últimos 90 días y el precio nuevo aplica **7 días después**. Lo que se paga antes conserva su precio en todas sus semanas.
- **Baja** si el promedio cae por debajo del 70 % del umbral del nivel actual (para que no suba y baje cada semana). Aplica de inmediato.
- El admin puede **fijar el nivel a mano** por ciudad en *Administración → Anuncios de vendedores* (o volverlo a automático).
- Umbrales y días de aviso: `AD_TRAFFIC_GROWTH`, `AD_TRAFFIC_NORMAL` y `AD_TIER_NOTICE_DAYS` en `.env`. Precios por nivel: `/django-admin/` → *Formatos de anuncio*.
- **Vistas de los anuncios:** se cuentan cuando el anuncio aparece en pantalla al menos 1 segundo (no al cargar la página), una vez por persona cada 30 minutos. Así los reportes al anunciante son reales.

### Lo que es fijo

| Concepto | Precio | Por qué no cambia con el tráfico |
|---|---|---|
| Plan Pro | $199/mes | Paga herramientas (estadísticas, equipo, carga masiva), no audiencia |
| Plan Yonke | $549/mes | Igual que Pro |
| Destacado | $29 por 7 días | Precio de prueba: tiene que ser fácil de comprar desde el día uno |
| Pago protegido | 6%, mínimo $25 | Cubre un costo fijo de la pasarela |


- Cada 4 semanas, 1 gratis. Pro −10 %, Yonke −20 % y 1 semana de cuadro incluida al mes.
- Se vende desde el próximo lunes hasta 8 semanas adelante. Al pagar se aparta el lugar.
- Revisión obligatoria; si no se aprueba antes de la primera semana, reembolso completo.
- El anuncio solo puede llevar a la tienda, pieza o paquete del propio vendedor (evita fraudes con enlaces externos).
- **Potencial por ciudad con todo vendido:** lanzamiento $950 por semana (~$4,100 al mes); crecimiento $1,530 (~$6,600 al mes); normal $2,170 (~$9,400 al mes).
- Abrir ciudades poco a poco (Juárez y Chihuahua primero) para que haya tráfico que justifique el precio.

## Planes vigentes

| | Gratis | Pro | Yonke |
|---|---|---|---|
| Precio | $0 | **$199/mes** | **$549/mes** |
| Comisión por venta | **0%** | **0%** | **0%** |
| Piezas activas | 25 | 300 | Ilimitadas |
| Tiendas | 1 | 3 | 10 |
| Personas en el equipo | 1 | 3 | 15 |
| Autos anunciados a la vez | 1 | 5 | 30 |
| Destacados incluidos al mes | 0 | 5 | 20 |
| Estadísticas | Totales | Completas (por día, por pieza, por tienda) | Completas |
| Carga masiva (Excel/CSV) | — | ✓ | ✓ |
| Pago protegido para sus clientes | ✓ | ✓ | ✓ |
| Insignia | — | Pro | Yonke |

Se aplican con la migración `billing/0008_ads_model_plans` y se cambian en `/django-admin/` → *Planes*.

### Por qué alguien paga Pro si publicar es gratis

1. **Prueba de valor:** el reporte de contactos (vistas, WhatsApp, llamadas, cómo llegar) le dice al yonke cuántos clientes le llegaron. Es lo que justifica la mensualidad.
2. **Capacidad:** 25 piezas alcanzan para probar; un yonke real tiene cientos.
3. **Carga masiva:** subir 300 piezas una por una no es opción.
4. **Equipo y sucursales:** empleados con su propia cuenta y varias tiendas.
5. **Destacados incluidos:** 5 al mes en Pro ya valen $145.

### Números de referencia

- 300 tiendas pagando un promedio de $300 son unos **$90,000 al mes**, fijos.
- Para ganar lo mismo con 5% de comisión harían falta **$1.8 millones al mes** en ventas dentro de la app.
- Cada 1,000 pesos vendidos con Pago protegido dejan $50 brutos (unos $9 netos después de pasarela).

## Cómo funciona en el código

- **Pago protegido opcional:** `Store.accepts_online_payment` y `User.accepts_online_payment` (vendedor particular). `Part.online_payment` y `Part.is_purchasable` deciden si aparece «Agregar al carrito».
- **Tarifa:** `orders.services.protected_fee()`; se guarda en `Payment.fee_total` y se suma al monto cobrado. Configurable con `PROTECTED_FEE_PERCENT` y `PROTECTED_FEE_MIN`.
- **Contactos:** app `leads` (`LeadEvent`). El frontend llama `POST /api/leads/` al ver una pieza, tienda o auto, y al tocar WhatsApp, Llamar o Cómo llegar. Sin IP: hash diario anónimo; deduplicado 30 min (vistas, 1 día). Estadísticas en `GET /api/leads/stats/` y en el reporte mensual.
- **Carga masiva:** `GET/POST /api/parts/import/` (`catalog/importer.py`), con vista previa, hasta 500 filas, CSV o Excel.
- **Publicidad por ciudad:** `Banner.state`, `Banner.city`, `advertiser`, `impressions`, `clicks`; el inicio manda `?state=&city=` según la primera dirección del usuario. Clics en `POST /api/banners/<id>/click/`.
- **Ingresos del admin:** tarifas de Pago protegido, planes y destacados.

## Pendientes antes de cobrar dinero real

1. **Pasarela real** (Mercado Pago, Conekta u OpenPay) en `apps/orders/gateway.py`, con webhooks.
2. **Dispersión al vendedor** de los pedidos con Pago protegido (split payments o transferencias) y retenciones fiscales.
3. **Contador y abogado:** retenciones en Pago protegido y revisión de los Términos v1.3.
4. **Vender la publicidad:** kit de medios con vistas por ciudad (ya lo da el panel de banners).
