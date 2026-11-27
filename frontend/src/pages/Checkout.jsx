import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { errorMessage } from "../api/client";
import { orderApi } from "../api/services";
import { EmptyState, Field, Loader } from "../components/common";
import { useCart } from "../context/CartContext";
import { useToast } from "../context/ToastContext";
import { formatMoney } from "../utils/format";
import { TEST_CARDS, cardBrand, formatCardNumber, formatExpiry, tokenizeTestCard } from "../utils/payments";

const BRAND_ICONS = { visa: "fa-cc-visa", mastercard: "fa-cc-mastercard", amex: "fa-cc-amex" };

export default function Checkout() {
  const { checkoutId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const { refresh } = useCart();
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState(false);
  const [card, setCard] = useState({ holder: "", number: "", expiry: "", cvc: "" });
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

  if (error) return <div className="container"><EmptyState icon="fa-receipt" title="No encontramos este pago" action={<Link to="/carrito" className="btn btn-dark">Volver al carrito</Link>} /></div>;
  if (!summary) return <Loader />;

  const expired = summary.orders.every((o) => o.status === "cancelada");
  const brand = cardBrand(card.number);

  const pay = async (e) => {
    e.preventDefault();
    let payload;
    try {
      payload = tokenizeTestCard(card);
    } catch (err) {
      return toast.error(err.message);
    }
    setPaying(true);
    try {
      await orderApi.pay(checkoutId, payload);
      refresh();
      navigate(`/checkout/${checkoutId}/resultado`, { replace: true });
    } catch (err) {
      if (err?.response?.status === 402) navigate(`/checkout/${checkoutId}/resultado`);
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
          <form className="pay-card" onSubmit={pay} noValidate>
            <div className="test-mode">
              <i className="fa-solid fa-flask" aria-hidden="true" />
              <div>
                <strong>Modo de pruebas</strong>
                <p>No se cobra dinero real. Usa una de estas tarjetas con cualquier fecha futura y cualquier CVC:</p>
                <ul>
                  {TEST_CARDS.map((c) => (
                    <li key={c.number}>
                      <button type="button" className="link-btn" onClick={() => setCard({ ...card, number: c.number })}>
                        {c.number}
                      </button>{" "}
                      <span className="muted">{c.result}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>

            <Field label="Nombre en la tarjeta" htmlFor="holder">
              <input id="holder" autoComplete="cc-name" value={card.holder} onChange={(e) => setCard({ ...card, holder: e.target.value })} />
            </Field>
            <Field label="Número de tarjeta" htmlFor="number">
              <div className="input-icon">
                <input
                  id="number"
                  inputMode="numeric"
                  autoComplete="cc-number"
                  placeholder="0000 0000 0000 0000"
                  value={card.number}
                  onChange={(e) => setCard({ ...card, number: formatCardNumber(e.target.value) })}
                />
                <i className={`fa-brands ${BRAND_ICONS[brand] || "fa-cc-stripe"}`} aria-hidden="true" />
              </div>
            </Field>
            <div className="row">
              <Field label="Vence" htmlFor="expiry">
                <input id="expiry" inputMode="numeric" autoComplete="cc-exp" placeholder="MM/AA" value={card.expiry} onChange={(e) => setCard({ ...card, expiry: formatExpiry(e.target.value) })} />
              </Field>
              <Field label="CVC" htmlFor="cvc">
                <input id="cvc" inputMode="numeric" autoComplete="cc-csc" maxLength={4} placeholder="123" value={card.cvc} onChange={(e) => setCard({ ...card, cvc: e.target.value.replace(/\D/g, "") })} />
              </Field>
            </div>
            <button className="btn btn-accent btn-block btn-lg" disabled={paying}>
              {paying ? "Procesando pago…" : `Pagar ${formatMoney(summary.payment.amount)}`}
            </button>
            <small className="muted center">
              <i className="fa-solid fa-lock" aria-hidden="true" /> El número de tu tarjeta no se guarda en YonkeParts.
            </small>
          </form>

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
