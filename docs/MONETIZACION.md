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

## Precios iniciales

| | Gratis | Pro | Yonke |
|---|---|---|---|
| Precio | $0 | $249/mes | $699/mes |
| Comisión por venta | 8% | 5% | 3.5% |
| Piezas activas | 15 | 200 | Ilimitadas |
| Tiendas | 1 | 3 | 10 |
| Destacados incluidos al mes | 0 | 5 | 20 |
| Insignia en perfil y publicaciones | — | Pro | Yonke |

Destacado individual: **$39 por 7 días**.

**Referencia de mercado:** Mercado Libre México cobra entre 8% y 16% en publicación Clásica y entre 12.5% y 20.5% en Premium, más cargos fijos por unidad. Con 8% en el plan Gratis, YonkeParts queda en el rango bajo; en los planes de pago queda claramente por debajo. Ese es el argumento de venta frente a los yonkes que ya venden ahí.

**Punto de equilibrio para el vendedor:**
- Pro conviene a partir de unos **$8,300 de ventas al mes**, porque 3 puntos de comisión ahorrados sobre $8,300 son $249.
- Yonke conviene frente a Pro a partir de unos **$30,000 al mes**, porque 1.5 puntos sobre $30,000 son $450, la diferencia entre los dos planes.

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
4. **Términos y condiciones** que expliquen comisiones, cancelaciones y reembolsos.
