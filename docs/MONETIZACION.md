# Monetización de YonkeParts

## Recomendación

Usar un modelo **freemium para vendedores** con tres fuentes de ingreso que se refuerzan entre sí:

1. **Comisión por venta** (ingreso principal): un porcentaje de cada pedido pagado.
2. **Planes mensuales para vendedores** (ingreso recurrente): Pro y Yonke bajan la comisión y dan más capacidad.
3. **Destacados** (ingreso por visibilidad): la pieza sale primero en búsquedas y en el inicio por 7 días.

Al comprador no se le cobra nada extra. Todo esto ya está implementado y se puede ajustar desde `/django-admin/` (modelo *Planes*) y con las variables `BOOST_PRICE` y `BOOST_DAYS`.

## Por qué este modelo y no otro

| Opción | ¿Viable? | Motivo |
|---|---|---|
| Premium para compradores | No | Comprar una autoparte es esporádico (cuando algo se descompone). Nadie paga una mensualidad por algo que usa dos veces al año. |
| Cobrar por publicar | No al inicio | Un marketplace nuevo necesita inventario. Si publicar cuesta, los yonkes no suben piezas y el comprador no encuentra nada. |
| Solo publicidad (banners de marcas) | Después | Requiere mucho tráfico para valer algo. Se deja para cuando haya audiencia; los banners del admin ya existen. |
| **Comisión por venta** | **Sí** | El pago ya pasa por la plataforma (checkout, QR, entrega), así que la comisión se cobra sola y solo cuando el vendedor gana. |
| **Planes para vendedores** | **Sí** | Los yonkes y talleres tienen inventarios grandes y varias sucursales: les conviene pagar una cuota fija para bajar la comisión y tener más espacio. |
| **Destacados** | **Sí** | Es barato, inmediato y fácil de entender. Los planes incluyen algunos cada mes, lo que hace atractivo subir de plan. |

## Precios vigentes (v2, noviembre 2026)

| | Gratis | Pro | Yonke |
|---|---|---|---|
| Precio | $0 | **$199/mes** (antes $249) | **$549/mes** (antes $699) |
| Comisión por venta | 8% | 5% | 3.5% |
| Piezas activas | 15 | 200 | Ilimitadas |
| Tiendas | 1 | 3 | 10 |
| Personas en el equipo | 1 | 3 | 15 |
| Autos anunciados a la vez | 1 | 5 | 30 |
| Destacados incluidos al mes | 0 | 5 | 20 |
| Insignia en perfil y publicaciones | — | Pro | Yonke |

Destacado individual: **$29 por 7 días** (antes $39).

Los precios se aplican con la migración `billing/0006_accessible_pricing_and_team_seats` y se pueden cambiar en `/django-admin/` → *Planes*. Las suscripciones vigentes conservan su periodo pagado; el precio nuevo aplica al renovar.

### Comparación con la competencia

| Plataforma | Qué cobra | Equipo |
|---|---|---|
| Mercado Libre | 8%–16% en Clásica y 12.5%–20.5% en Premium, más cargo fijo por unidad. Autos: publicación gratuita. | Sin gestión de pedidos por empleado |
| Tiendanube | $0 (con comisión), $149 y $374 al mes; además la pasarela cobra aparte. | Usuarios limitados por plan |
| Facebook Marketplace | Gratis, sin pago en línea ni protección de entrega. | No |
| **YonkeParts** | 8% Gratis, 5% Pro ($199), 3.5% Yonke ($549). Autos gratis (solo publicidad). | 1 / 3 / 15 personas, sin costo extra por persona |

Por qué estos precios:

1. **Gratis queda en el piso de Mercado Libre** (8%) sin cargo fijo por unidad, que en piezas baratas (menos de $300) es lo que más le duele al vendedor.
2. **Pro a $199** queda entre los dos planes de pago de Tiendanube, pero incluye tráfico (el marketplace) y entrega con QR, cosas que una tienda propia no tiene.
3. **Yonke a $549** sigue siendo menos que el sueldo de un día de un empleado y cubre hasta 15 personas y 10 sucursales; el valor está en el equipo y en la comisión de 3.5%.
4. **Los equipos no cobran por persona**: el lugar de equipo es el incentivo para subir de plan, no un cargo nuevo. Un yonke con mostrador y bodega necesita al menos 2–3 personas, por eso Pro trae 3.
5. **Autos gratis**: Mercado Libre ya los publica gratis, así que cobrar no es competitivo. Se limita la cantidad por plan y sirven para atraer yonkes que compran autos para desarme.

**Punto de equilibrio para el vendedor:**
- Pro conviene a partir de unos **$6,633 de ventas al mes**, porque 3 puntos de comisión ahorrados sobre $6,633 son $199.
- Yonke conviene frente a Pro a partir de unos **$23,333 al mes**, porque 1.5 puntos sobre $23,333 son $350, la diferencia entre los dos planes.

**Impacto para YonkeParts:** el ingreso principal sigue siendo la comisión. Bajar la mensualidad reduce la barrera para pasar a Pro; con 100 vendedores Pro el ingreso recurrente es $19,900 al mes, y cada uno que vende $10,000 al mes deja además $500 de comisión.

## Cómo funciona en el código

- `backend/apps/billing/`: modelos `Plan`, `Subscription`, `Boost` y `Charge`, y las reglas en `services.py`.
- Comisión: se calcula al aprobarse el pago, con el plan del vendedor en ese momento, y se guarda en cada pedido (`commission_percent`, `commission_amount`, `seller_payout`). Las ventas del admin (tienda oficial) no pagan comisión.
- Límites: al publicar o reactivar una pieza y al abrir una tienda se valida el plan del vendedor.
- Destacados: primero se usa un crédito del plan; si ya no quedan, se cobra con la pasarela. Si la pieza ya está destacada, el periodo nuevo se encadena al anterior.
- Las piezas destacadas aparecen primero en el catálogo (orden por defecto) y en la sección «Destacados» del inicio.
- Panel del admin → **Ingresos**: GMV, comisiones, suscripciones, destacados, ingreso mensual recurrente y últimos cobros.

## Pendientes antes de cobrar dinero real

1. **Pasarela real.** Conectar Mercado Pago, Conekta u OpenPay en `apps/orders/gateway.py`:
   - Para los planes, usar sus **suscripciones recurrentes**. Hoy la renovación es manual: se paga un mes y vence.
   - Confirmar los pagos con **webhooks**.
2. **Dispersión al vendedor.** La plataforma cobra el total y debe pagarle al vendedor su `seller_payout`, por ejemplo con split payments de Mercado Pago o con transferencias programadas.
3. **Fiscal.** Desde 2026 hay un régimen de retenciones de ISR e IVA para plataformas digitales que intermedian ventas. Revisarlo con un contador antes de operar con dinero real, porque afecta cuánto recibe el vendedor y qué datos fiscales hay que pedirle (RFC).
4. **Términos y condiciones** que expliquen comisiones, cancelaciones y reembolsos (ya incluidos en la v1.2; revisarlos con un abogado).
