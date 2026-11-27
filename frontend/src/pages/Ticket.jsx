import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { orderApi } from "../api/services";
import { Loader } from "../components/common";
import { formatDate, formatMoney } from "../utils/format";

/** Ticket electrónico imprimible (Imprimir → Guardar como PDF). */
export default function Ticket() {
  const { code } = useParams();
  const [order, setOrder] = useState(null);

  useEffect(() => {
    orderApi.get(code).then(setOrder);
  }, [code]);

  if (!order) return <Loader />;
  const p = order.payment;

  return (
    <div className="ticket-page">
      <div className="ticket-actions no-print">
        <Link to={`/pedidos/${order.code}`} className="btn btn-ghost">
          <i className="fa-solid fa-arrow-left" aria-hidden="true" /> Volver al pedido
        </Link>
        <button className="btn btn-dark" onClick={() => window.print()}>
          <i className="fa-solid fa-print" aria-hidden="true" /> Imprimir o guardar PDF
        </button>
      </div>

      <article className="ticket">
        <header>
          <div className="logo-text">
            Yonke<b>Parts</b>
          </div>
          <p>Ticket de compra electrónico</p>
        </header>
        <dl className="ticket-meta">
          <div><dt>Folio</dt><dd>{order.code}</dd></div>
          <div><dt>Fecha de pago</dt><dd>{formatDate(order.paid_at || order.created_at, true)}</dd></div>
          <div><dt>Comprador</dt><dd>{order.buyer_username}</dd></div>
          <div><dt>Vendedor</dt><dd>{order.store_name || order.seller_username}</dd></div>
          <div><dt>Estado</dt><dd>{order.status_label}</dd></div>
        </dl>
        <table className="ticket-items">
          <thead>
            <tr>
              <th>Pieza</th>
              <th>Cant.</th>
              <th>Importe</th>
            </tr>
          </thead>
          <tbody>
            {order.items.map((i) => (
              <tr key={i.id}>
                <td>
                  {i.title}
                  {i.discount_percent > 0 && <small> (−{i.discount_percent}%)</small>}
                </td>
                <td>{i.quantity}</td>
                <td>{formatMoney(i.line_total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="ticket-total">
          <span>Total pagado</span>
          <strong>{formatMoney(order.total)}</strong>
        </div>
        {p && (
          <p className="ticket-pay">
            Pago con {p.card_brand} terminación {p.card_last4}. Referencia {p.provider_reference}.
          </p>
        )}
        {order.pickup_address && (
          <p className="ticket-pay">
            <strong>Recoger en:</strong> {order.pickup_address}
          </p>
        )}
        {order.qr ? (
          <div className="ticket-qr">
            <img src={order.qr.image} alt="Código QR de recolección" />
            <small>Presenta este QR al recoger tu pieza, o dicta tu código de entrega:</small>
            <strong className="pickup-code small">
              {order.qr.code.slice(0, 3)} {order.qr.code.slice(3)}
            </strong>
          </div>
        ) : order.status === "entregada" ? (
          <p className="ticket-note">
            <strong>Pieza entregada</strong> el {formatDate(order.delivered_at, true)}.
          </p>
        ) : (
          <p className="ticket-note">
            Tu código QR de recolección aparecerá en tu pedido cuando el vendedor marque la pieza como lista.
          </p>
        )}
        <footer>Gracias por comprar en YonkeParts.</footer>
      </article>
    </div>
  );
}
