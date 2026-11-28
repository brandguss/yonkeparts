import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { orderApi } from "../../api/services";
import { EmptyState, Loader } from "../../components/common";
import { formatMoney } from "../../utils/format";
import { playSound } from "../../utils/sound";

/**
 * Página que abre el vendedor al escanear el QR del comprador.
 * URL: /panel/entregar/<folio>?t=<token>
 */
export default function DeliverOrder() {
  const { code } = useParams();
  const [params] = useSearchParams();
  const token = params.get("t") || "";
  const [order, setOrder] = useState(null);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    orderApi
      .get(code)
      .then((o) => {
        setOrder(o);
        if (o.status === "entregada") setDone(true);
      })
      .catch(() => setError("No tienes acceso a este pedido. Inicia sesión con la cuenta del vendedor."));
  }, [code]);

  const confirm = async () => {
    setBusy(true);
    try {
      setOrder(await orderApi.confirmPickup(code, token));
      setDone(true);
      playSound("complete");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (error && !order) return <EmptyState icon="fa-lock" title={error} />;
  if (!order) return <Loader />;

  return (
    <div className="deliver-page">
      {done ? (
        <div className="result-card ok">
          <span className="result-icon" aria-hidden="true">
            <i className="fa-solid fa-handshake" />
          </span>
          <h1>Entrega confirmada</h1>
          <p>El pedido {order.code} quedó como entregado.</p>
          <Link to="/panel/pedidos" className="btn btn-dark">
            Volver a mis ventas
          </Link>
        </div>
      ) : (
        <div className="result-card">
          <h1>Entregar pedido {order.code}</h1>
          <p>
            Comprador: <strong>{order.buyer_username}</strong>
          </p>
          <ul className="deliver-items">
            {order.items.map((i) => (
              <li key={i.id}>
                {i.quantity} × {i.title}
              </li>
            ))}
          </ul>
          <p>Total pagado: {formatMoney(order.total)}</p>
          {order.viewer_role === "buyer" ? (
            <p className="form-error">Este código lo debe escanear el vendedor, no el comprador.</p>
          ) : order.status !== "lista" ? (
            <p className="form-error">Primero marca el pedido como «Lista para recoger». Estado actual: {order.status_label}.</p>
          ) : (
            <>
              <p className="muted">Revisa que entregas la pieza correcta antes de confirmar.</p>
              {error && <p className="form-error">{error}</p>}
              <button className="btn btn-accent btn-lg btn-block" onClick={confirm} disabled={busy || !token}>
                {busy ? "Confirmando…" : "Confirmar entrega"}
              </button>
            </>
          )}
        </div>
      )}
    </div>
  );
}
