import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { errorMessage } from "../api/client";
import { orderApi } from "../api/services";
import { EmptyState } from "../components/common";
import { useCart } from "../context/CartContext";
import { useToast } from "../context/ToastContext";
import { fitment, formatMoney } from "../utils/format";

export default function Cart() {
  const { cart, update, remove, busy } = useCart();
  const toast = useToast();
  const navigate = useNavigate();
  const [creating, setCreating] = useState(false);

  const unavailable = cart.items.filter((i) => !i.available);

  const checkout = async () => {
    setCreating(true);
    try {
      const data = await orderApi.checkout();
      navigate(`/checkout/${data.payment.checkout_id}`);
    } catch (err) {
      const errors = err?.response?.data?.errors;
      (errors || [errorMessage(err)]).forEach((m) => toast.error(m));
    } finally {
      setCreating(false);
    }
  };

  if (!cart.items.length)
    return (
      <div className="container">
        <EmptyState icon="fa-cart-shopping" title="Tu carrito está vacío" action={<Link to="/buscar" className="btn btn-dark">Buscar piezas</Link>}>
          Agrega piezas desde el catálogo y aquí las verás.
        </EmptyState>
      </div>
    );

  // Agrupa por vendedor/tienda: cada grupo será un pedido independiente
  const groups = cart.items.reduce((acc, item) => {
    const key = item.part.store?.name || item.part.seller_username;
    (acc[key] = acc[key] || []).push(item);
    return acc;
  }, {});

  return (
    <div className="container cart-page">
      <h1>Tu carrito</h1>
      <div className="cart-layout">
        <div className="cart-groups">
          {Object.entries(groups).map(([seller, items]) => (
            <section key={seller} className="cart-group">
              <h2>
                <i className="fa-solid fa-store" aria-hidden="true" /> {seller}
              </h2>
              {items.map((item) => (
                <article key={item.id} className={`cart-item ${item.available ? "" : "unavailable"}`}>
                  <Link to={`/partes/${item.part.id}`} className="cart-thumb">
                    {item.part.main_image ? <img src={item.part.main_image} alt="" /> : <i className="fa-solid fa-car-battery" aria-hidden="true" />}
                  </Link>
                  <div className="cart-info">
                    <small className="part-fitment">{fitment(item.part)}</small>
                    <Link to={`/partes/${item.part.id}`}>{item.part.title}</Link>
                    {!item.available && <small className="error-text">Ya no está disponible en esa cantidad.</small>}
                  </div>
                  <select
                    value={item.quantity}
                    disabled={busy}
                    onChange={(e) => update(item.id, Number(e.target.value))}
                    aria-label="Cantidad"
                  >
                    {Array.from({ length: Math.max(1, Math.min(item.part.stock, 10)) }, (_, i) => i + 1).map((n) => (
                      <option key={n}>{n}</option>
                    ))}
                  </select>
                  <strong className="cart-price">{formatMoney(item.subtotal)}</strong>
                  <button className="icon-btn" onClick={() => remove(item.id)} aria-label="Quitar del carrito" disabled={busy}>
                    <i className="fa-regular fa-trash-can" aria-hidden="true" />
                  </button>
                </article>
              ))}
            </section>
          ))}
        </div>

        <aside className="summary-card">
          <h2>Resumen</h2>
          <div className="summary-row">
            <span>Piezas</span>
            <span>{cart.count}</span>
          </div>
          <div className="summary-row">
            <span>Piezas</span>
            <span>{formatMoney(cart.total)}</span>
          </div>
          <div className="summary-row">
            <span>
              Tarifa de Pago protegido <small className="muted">(5%, mín. $19)</small>
            </span>
            <span>{formatMoney(cart.protected_fee)}</span>
          </div>
          <div className="summary-row total">
            <span>Total</span>
            <strong>{formatMoney(cart.grand_total)}</strong>
          </div>
          {Object.keys(groups).length > 1 && (
            <p className="muted small">
              Tu compra se dividirá en {Object.keys(groups).length} pedidos, uno por vendedor. Pagas una sola vez.
            </p>
          )}
          <button className="btn btn-accent btn-block btn-lg" onClick={checkout} disabled={creating || unavailable.length > 0}>
            {creating ? "Preparando pago…" : "Continuar al pago"}
          </button>
          {unavailable.length > 0 && <small className="error-text">Quita las piezas no disponibles para continuar.</small>}
        </aside>
      </div>
    </div>
  );
}
