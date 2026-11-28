/**
 * Para el comprador: ventas por fuera que un vendedor dice que le hizo.
 * Confirma («Sí, la compré») para poder calificar, o «No la reconozco».
 */
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { errorMessage } from "../api/client";
import { directSaleApi } from "../api/services";
import { useToast } from "../context/ToastContext";
import { formatDate, formatMoney } from "../utils/format";
import ReviewPrompt from "./ReviewPrompt";

export default function DirectPurchases() {
  const toast = useToast();
  const [params] = useSearchParams();
  const focusId = Number(params.get("confirmar")) || null;
  const [sales, setSales] = useState([]);
  const [busy, setBusy] = useState(null);

  const load = () => directSaleApi.toConfirm().then(setSales).catch(() => setSales([]));
  useEffect(() => {
    load();
  }, []);

  useEffect(() => {
    if (focusId && sales.length) document.getElementById(`direct-${focusId}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [focusId, sales]);

  const respond = async (sale, accept) => {
    setBusy(sale.id);
    try {
      await directSaleApi.respond(sale.id, accept);
      toast.success(accept ? "¡Gracias! Ya puedes calificar la compra." : "Listo, le avisamos al vendedor.", accept ? "complete" : "success");
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  if (!sales.length) return null;
  const pending = sales.filter((s) => s.buyer_status === "pendiente");
  const confirmed = sales.filter((s) => s.buyer_status === "confirmada");

  return (
    <div className="stack direct-purchases">
      {pending.map((s) => (
        <section key={s.id} id={`direct-${s.id}`} className={`card confirm-purchase ${focusId === s.id ? "focus" : ""}`}>
          <div className="order-thumb">{s.image ? <img src={s.image} alt="" /> : <i className="fa-solid fa-handshake" aria-hidden="true" />}</div>
          <div className="grow">
            <strong>¿Compraste esto por trato directo?</strong>
            <span>
              {s.store_name || `@${s.seller_username}`} registró que te vendió <strong>{s.quantity} × {s.title}</strong> por {formatMoney(s.total)} el{" "}
              {formatDate(s.created_at)}.
            </span>
            <small className="muted">Si confirmas, podrás calificar al vendedor. No se te cobra nada.</small>
          </div>
          <div className="row wrap">
            <button className="btn btn-accent btn-sm" disabled={busy === s.id} onClick={() => respond(s, true)}>
              Sí, la compré
            </button>
            <button className="btn btn-ghost btn-sm" disabled={busy === s.id} onClick={() => respond(s, false)}>
              No la reconozco
            </button>
          </div>
        </section>
      ))}
      {confirmed.map((s) => (
        <ReviewPrompt
          key={s.id}
          parts={s.parts}
          storageKey={`yp_review_direct_${s.id}`}
          focus={focusId === s.id}
          title={`Califica tu compra a ${s.store_name || "@" + s.seller_username}`}
        />
      ))}
    </div>
  );
}
