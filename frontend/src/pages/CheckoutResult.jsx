import { useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { orderApi } from "../api/services";
import { Loader } from "../components/common";
import { formatMoney } from "../utils/format";
import { playSound } from "../utils/sound";

/** Confirmación de pago (aprobado) o aviso de rechazo con opción de reintentar. */
export default function CheckoutResult() {
  const { checkoutId } = useParams();
  const [data, setData] = useState(null);

  const { state } = useLocation();

  useEffect(() => {
    orderApi.checkoutDetail(checkoutId).then((d) => {
      setData(d);
      // Suena solo al venir del pago, no al volver a abrir la página
      if (state?.justPaid) playSound(d.payment.status === "aprobado" ? "payment" : "error");
    });
  }, [checkoutId]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!data) return <Loader />;
  const { payment, orders } = data;
  const approved = payment.status === "aprobado";

  return (
    <div className="container result-page">
      <div className={`result-card ${approved ? "ok" : "fail"}`}>
        <span className="result-icon" aria-hidden="true">
          <i className={`fa-solid ${approved ? "fa-circle-check" : "fa-circle-xmark"}`} />
        </span>
        {approved ? (
          <>
            <h1>¡Pago aprobado!</h1>
            <p>
              Pagaste {formatMoney(payment.amount)} con {payment.card_brand} terminación {payment.card_last4}. Tu ticket
              electrónico ya está listo y te avisaremos en cada paso. Cuando el vendedor marque tu pieza como lista,
              aparecerá tu código QR para recogerla.
            </p>
            <p className="muted small">Referencia de pago: {payment.provider_reference}</p>
          </>
        ) : (
          <>
            <h1>Pago rechazado</h1>
            <p>{payment.failure_reason || "La pasarela no aprobó el cargo."} No se realizó ningún cobro.</p>
            <Link to={`/checkout/${checkoutId}`} className="btn btn-accent">
              Intentar con otra tarjeta
            </Link>
          </>
        )}
      </div>

      {approved && (
        <div className="result-orders">
          {orders.map((o) => (
            <article key={o.code} className="result-order">
              <div>
                <strong>Folio {o.code}</strong>
                <span className="muted">{o.store_name || o.seller_username} · {formatMoney(o.total)}</span>
              </div>
              <div className="row">
                <Link to={`/ticket/${o.code}`} className="btn btn-ghost btn-sm">
                  <i className="fa-solid fa-receipt" aria-hidden="true" /> Ver ticket
                </Link>
                <Link to={`/pedidos/${o.code}`} className="btn btn-dark btn-sm">
                  Seguir mi pedido
                </Link>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
