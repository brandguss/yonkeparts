import { ORDER_STEPS, formatDate } from "../utils/format";

/** Barra de progreso del pedido: Pagado → Alistando → Lista → Entregada. */
export default function OrderTimeline({ order }) {
  if (order.status === "cancelada") {
    return (
      <div className="timeline-cancelled">
        <i className="fa-solid fa-ban" aria-hidden="true" /> Pedido cancelado {order.cancel_reason && `· ${order.cancel_reason}`}
      </div>
    );
  }
  if (order.status === "pendiente_pago") {
    return (
      <div className="timeline-cancelled pending">
        <i className="fa-regular fa-clock" aria-hidden="true" /> Esperando tu pago
      </div>
    );
  }
  const current = ORDER_STEPS.findIndex((s) => s.status === order.status);
  const dates = {
    pagado: order.paid_at,
    alistando: order.preparing_at,
    lista: order.ready_at,
    entregada: order.delivered_at,
  };
  return (
    <ol className="timeline" aria-label="Progreso del pedido">
      {ORDER_STEPS.map((step, i) => {
        const state = i < current ? "done" : i === current ? "current" : "todo";
        return (
          <li key={step.status} className={`timeline-step ${state}`} aria-current={state === "current" ? "step" : undefined}>
            <span className="timeline-dot">
              <i className={`fa-solid ${state === "done" ? "fa-check" : step.icon}`} aria-hidden="true" />
            </span>
            <span className="timeline-label">{step.label}</span>
            {dates[step.status] && <small>{formatDate(dates[step.status], true)}</small>}
          </li>
        );
      })}
    </ol>
  );
}
