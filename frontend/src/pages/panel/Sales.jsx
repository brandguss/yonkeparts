import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { orderApi } from "../../api/services";
import { useToast } from "../../context/ToastContext";
import { OrderList } from "../MyOrders";

/** Entrega rápida: el comprador dicta su código y el vendedor lo escribe aquí. */
function DeliverByCode() {
  const toast = useToast();
  const navigate = useNavigate();
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const digits = code.replace(/\D/g, "");

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const order = await orderApi.pickupByCode(digits);
      toast.success(`Pedido ${order.code} entregado.`, "complete");
      navigate(`/panel/ventas/${order.code}`);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="deliver-code-box" onSubmit={submit}>
      <i className="fa-solid fa-key" aria-hidden="true" />
      <div>
        <strong>Entregar con código</strong>
        <small className="muted">Si el comprador no puede mostrar el QR, escribe su código de 6 dígitos.</small>
      </div>
      <input
        className="code-input"
        inputMode="numeric"
        placeholder="000 000"
        value={code}
        onChange={(e) => {
          const d = e.target.value.replace(/\D/g, "").slice(0, 6);
          setCode(d.length > 3 ? `${d.slice(0, 3)} ${d.slice(3)}` : d);
        }}
        aria-label="Código de entrega"
      />
      <button className="btn btn-accent" disabled={busy || digits.length !== 6}>
        {busy ? "Verificando…" : "Confirmar entrega"}
      </button>
    </form>
  );
}

export default function Sales({ embedded = false }) {
  return (
    <div className="stack">
      {!embedded && <h1>Mis ventas</h1>}
      <p className="muted">
        Cuando te paguen, alista la pieza y márcala como lista. El comprador recibirá su código QR y su código de
        entrega; escanea el QR o escribe el código al entregar para cerrar la venta.
      </p>
      <DeliverByCode />
      <OrderList
        fetcher={orderApi.sales}
        linkTo={(o) => `/panel/ventas/${o.code}`}
        emptyTitle="Aún no tienes ventas"
        emptyText="Cuando alguien compre una de tus piezas, aparecerá aquí."
        showBuyer
      />
    </div>
  );
}
