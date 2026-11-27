import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { errorMessage } from "../api/client";
import { orderApi } from "../api/services";
import CardForm from "../components/CardForm";
import { EmptyState, Loader } from "../components/common";
import { useCart } from "../context/CartContext";
import { useToast } from "../context/ToastContext";
import { formatMoney } from "../utils/format";

export default function Checkout() {
  const { checkoutId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const { refresh } = useCart();
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState(false);
  const [paying, setPaying] = useState(false);

  useEffect(() => {
    orderApi
      .checkoutDetail(checkoutId)
      .then((data) => {
        if (data.payment.status === "aprobado") navigate(`/checkout/${checkoutId}/resultado`, { replace: true });
        else setSummary(data);
      })
      .catch(() => setError(true));
  }, [checkoutId, navigate]);

  if (error)
    return (
      <div className="container">
        <EmptyState icon="fa-receipt" title="No encontramos este pago" action={<Link to="/carrito" className="btn btn-dark">Volver al carrito</Link>} />
      </div>
    );
  if (!summary) return <Loader />;

  const expired = summary.orders.every((o) => o.status === "cancelada");

  const pay = async (payload) => {
    setPaying(true);
    try {
      await orderApi.pay(checkoutId, payload);
      refresh();
      navigate(`/checkout/${checkoutId}/resultado`, { replace: true, state: { justPaid: true } });
    } catch (err) {
      if (err?.response?.status === 402) navigate(`/checkout/${checkoutId}/resultado`, { state: { justPaid: true } });
      else toast.error(errorMessage(err));
    } finally {
      setPaying(false);
    }
  };

  return (
    <div className="container checkout-page">
      <h1>Pago</h1>
      {expired ? (
        <EmptyState icon="fa-hourglass-end" title="Este pago ya venció" action={<Link to="/carrito" className="btn btn-dark">Volver al carrito</Link>}>
          Genera el pago de nuevo desde tu carrito.
        </EmptyState>
      ) : (
        <div className="cart-layout">
          <div className="pay-card">
            <CardForm submitLabel={`Pagar ${formatMoney(summary.payment.amount)}`} busy={paying} onSubmit={pay} />
          </div>
          <aside className="summary-card">
            <h2>Tu compra</h2>
            {summary.orders.map((o) => (
              <div key={o.code} className="summary-order">
                <div className="summary-row">
                  <span>
                    <i className="fa-solid fa-store" aria-hidden="true" /> {o.store_name || o.seller_username}
                  </span>
                  <span>{formatMoney(o.total)}</span>
                </div>
                <small className="muted">
                  Folio {o.code} · {o.items_count} pieza{o.items_count !== 1 && "s"}
                </small>
              </div>
            ))}
            {Number(summary.payment.fee_total) > 0 && (
              <div className="summary-row">
                <span>Tarifa de Pago protegido</span>
                <span>{formatMoney(summary.payment.fee_total)}</span>
              </div>
            )}
            <div className="summary-row total">
              <span>Total a pagar</span>
              <strong>{formatMoney(summary.payment.amount)}</strong>
            </div>
            {summary.payment.status === "rechazado" && (
              <p className="form-error">Último intento rechazado: {summary.payment.failure_reason}</p>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}
