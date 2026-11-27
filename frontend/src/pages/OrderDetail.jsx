import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { errorMessage } from "../api/client";
import { orderApi, reviewApi } from "../api/services";
import { EmptyState, Field, Loader, Modal, StarRating, StatusBadge } from "../components/common";
import OrderTimeline from "../components/OrderTimeline";
import ReportModal from "../components/ReportModal";
import { WhatsAppButton } from "../components/social";
import { AssignControl } from "../components/team";
import { useToast } from "../context/ToastContext";
import { formatDate, formatMoney } from "../utils/format";

const ADVANCE_LABEL = { pagado: "Empezar a alistar la pieza", alistando: "Marcar como lista para recoger" };

/** Detalle del pedido. Lo usan comprador (seguimiento + QR) y vendedor (acciones). */
/**
 * Al recibir la pieza: pide calificación y reseña de cada pieza (también las de un paquete).
 * Es opcional: se puede cerrar con «Ahora no» y se vuelve a ofrecer solo desde la notificación.
 */
function ReviewPrompt({ order, focus }) {
  const toast = useToast();
  const storageKey = `yp_review_skip_${order.code}`;
  const parts = [];
  order.items.forEach((item) => {
    if (item.part) parts.push({ id: item.part, title: item.title });
    (item.components || []).forEach((c) => parts.push({ id: c.part, title: c.title }));
  });
  const unique = parts.filter((p, i) => p.id && parts.findIndex((x) => x.id === p.id) === i);
  const [pending, setPending] = useState(null);
  const [forms, setForms] = useState({});
  const [hidden, setHidden] = useState(() => {
    try {
      return !focus && localStorage.getItem(storageKey) === "1";
    } catch {
      return false;
    }
  });

  useEffect(() => {
    // Solo las piezas que todavía no calificó
    Promise.all(unique.map((p) => reviewApi.list(p.id).then((d) => ((d.results || d).some((r) => r.is_mine) ? null : p)).catch(() => p))).then((list) =>
      setPending(list.filter(Boolean))
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [order.code]);

  useEffect(() => {
    if (focus && pending?.length) document.getElementById("review-prompt")?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [focus, pending]);

  if (hidden || !pending || pending.length === 0) return null;

  const send = async (part) => {
    const form = forms[part.id] || {};
    if (!form.rating) return toast.error("Elige de 1 a 5 estrellas.");
    try {
      await reviewApi.create({ part: part.id, rating: form.rating, comment: form.comment || "" });
      toast.success("¡Gracias por tu reseña!", "complete");
      setPending((list) => list.filter((p) => p.id !== part.id));
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  return (
    <section className="card review-prompt" id="review-prompt">
      <h2>
        <i className="fa-solid fa-star" aria-hidden="true" /> ¿Qué tal tu compra?
      </h2>
      <p className="muted">Tu calificación ayuda a otros compradores y al vendedor. Es opcional.</p>
      {pending.map((part) => (
        <div key={part.id} className="review-part">
          <strong>{part.title}</strong>
          <StarRating value={forms[part.id]?.rating || 0} onChange={(rating) => setForms({ ...forms, [part.id]: { ...forms[part.id], rating } })} size="lg" />
          <Field htmlFor={`rv-${part.id}`} optional label="Reseña">
            <textarea
              id={`rv-${part.id}`}
              rows={2}
              maxLength={1000}
              placeholder="¿La pieza llegó como se describía? ¿Cómo te atendieron?"
              value={forms[part.id]?.comment || ""}
              onChange={(e) => setForms({ ...forms, [part.id]: { ...forms[part.id], comment: e.target.value } })}
            />
          </Field>
          <button className="btn btn-accent btn-sm align-start" onClick={() => send(part)}>
            Enviar calificación
          </button>
        </div>
      ))}
      <button
        className="link-btn"
        onClick={() => {
          try {
            localStorage.setItem(storageKey, "1");
          } catch {
            /* sin almacenamiento */
          }
          setHidden(true);
        }}
      >
        Ahora no
      </button>
    </section>
  );
}

export default function OrderDetail() {
  const [params] = useSearchParams();
  const { code } = useParams();
  const toast = useToast();
  const [order, setOrder] = useState(null);
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState(false);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [pickupToken, setPickupToken] = useState("");
  const [reportOpen, setReportOpen] = useState(false);

  useEffect(() => {
    orderApi.get(code).then(setOrder).catch(() => setError(true));
  }, [code]);

  if (error) return <div className="container"><EmptyState icon="fa-receipt" title="No encontramos este pedido" /></div>;
  if (!order) return <Loader />;

  const run = async (fn, message, sound) => {
    setBusy(true);
    try {
      setOrder(await fn());
      toast.success(message, sound);
      return true;
    } catch (err) {
      toast.error(errorMessage(err));
      return false;
    } finally {
      setBusy(false);
    }
  };

  const isBuyer = order.viewer_role === "buyer";
  // (params se usa para abrir directo la reseña desde la notificación de entrega)
  const can = (a) => order.actions.includes(a);

  return (
    <div className="container page order-detail">
      <div className="page-head">
        <div>
          <h1>Pedido {order.code}</h1>
          <p className="muted">
            {isBuyer ? `Vendedor: ${order.store_name || order.seller_username}` : `Comprador: ${order.buyer_username}`} · {formatDate(order.created_at, true)}
          </p>
        </div>
        <StatusBadge status={order.status} label={order.status_label} />
      </div>

      <OrderTimeline order={order} />

      {isBuyer && order.status === "entregada" && <ReviewPrompt order={order} focus={params.get("calificar") === "1"} />}

      <div className="order-detail-grid">
        <div className="stack">
          {/* QR del comprador cuando la pieza está lista */}
          {order.qr && (
            <section className="qr-card">
              <img src={order.qr.image} alt={`Código QR para recoger el pedido ${order.code}`} />
              <div>
                <h2>Tu pieza está lista</h2>
                <p>Muestra este QR al vendedor cuando recojas. Si no puede escanearlo, díctale tu código de entrega:</p>
                <p className="pickup-code" aria-label={`Código de entrega ${order.qr.code.split("").join(" ")}`}>
                  {order.qr.code.slice(0, 3)} {order.qr.code.slice(3)}
                </p>
                <p className="muted small">Folio {order.code}. No compartas el QR ni el código con nadie más.</p>
              </div>
            </section>
          )}

          {/* Equipo de la tienda: quién atiende el pedido */}
          {!isBuyer && order.store_slug && <AssignControl order={order} onChange={setOrder} />}

          {/* Acciones del vendedor */}
          {!isBuyer && (can("advance") || can("confirm_pickup")) && (
            <section className="seller-actions">
              <h2>Siguiente paso</h2>
              {can("advance") && (
                <button className="btn btn-accent btn-lg" disabled={busy} onClick={() => run(() => orderApi.advance(order.code), "Pedido actualizado.")}>
                  {ADVANCE_LABEL[order.status]}
                </button>
              )}
              {can("confirm_pickup") && (
                <div className="stack">
                  <p>
                    Escanea el QR del comprador con la cámara de tu celular: se abrirá la página de entrega. Si no se
                    puede escanear, pídele su <strong>código de entrega de 6 dígitos</strong>.
                  </p>
                  <form
                    className="row"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const digits = pickupToken.replace(/\D/g, "");
                      run(() => orderApi.confirmWithCode(order.code, digits), "Entrega confirmada.", "complete");
                    }}
                  >
                    <input
                      className="code-input"
                      inputMode="numeric"
                      maxLength={7}
                      placeholder="000 000"
                      value={pickupToken}
                      onChange={(e) => {
                        const d = e.target.value.replace(/\D/g, "").slice(0, 6);
                        setPickupToken(d.length > 3 ? `${d.slice(0, 3)} ${d.slice(3)}` : d);
                      }}
                      aria-label="Código de entrega"
                    />
                    <button className="btn btn-dark" disabled={busy || pickupToken.replace(/\D/g, "").length !== 6}>
                      Confirmar entrega
                    </button>
                  </form>
                </div>
              )}
            </section>
          )}

          <section className="card">
            <h2>Piezas</h2>
            {order.items.map((item) => (
              <div key={item.id} className="order-item">
                <div className="order-thumb">{item.image ? <img src={item.image} alt="" /> : <i className="fa-solid fa-box" aria-hidden="true" />}</div>
                <div className="order-main">
                  {item.part ? <Link to={`/partes/${item.part}`}>{item.title}</Link> : <span>{item.title}</span>}
                  <small className="muted">
                    {item.quantity} × {formatMoney(item.final_unit_price)}
                    {item.discount_percent > 0 && ` (−${item.discount_percent}%)`}
                  </small>
                  {item.components?.length > 0 && (
                    <small className="muted">Incluye: {item.components.map((c) => `${c.quantity > 1 ? c.quantity + "× " : ""}${c.title}`).join(", ")}</small>
                  )}
                </div>
                <strong>{formatMoney(item.line_total)}</strong>
              </div>
            ))}
            <div className="summary-row">
              <span>Subtotal</span>
              <span>{formatMoney(order.subtotal)}</span>
            </div>
            {Number(order.discount_total) > 0 && (
              <div className="summary-row">
                <span>Descuentos</span>
                <span>−{formatMoney(order.discount_total)}</span>
              </div>
            )}
            <div className="summary-row total">
              <span>Total</span>
              <strong>{formatMoney(order.total)}</strong>
            </div>
          </section>
        </div>

        <aside className="stack">
          {order.contact_whatsapp && (
            <WhatsAppButton
              href={order.contact_whatsapp}
              label={isBuyer ? "Escribir al vendedor" : "Escribir al comprador"}
              block
            />
          )}
          {order.commission && Number(order.commission.amount) > 0 && (
            <section className="card">
              <h2>Tu ganancia</h2>
              <div className="summary-row">
                <span>Venta</span>
                <span>{formatMoney(order.total)}</span>
              </div>
              <div className="summary-row">
                <span>Comisión YonkeParts ({Number(order.commission.percent)}%)</span>
                <span>−{formatMoney(order.commission.amount)}</span>
              </div>
              <div className="summary-row total">
                <span>Recibes</span>
                <strong>{formatMoney(order.commission.payout)}</strong>
              </div>
              <Link to="/panel/plan" className="link small">
                Baja tu comisión con un plan Pro
              </Link>
            </section>
          )}
          {order.pickup_address && (
            <section className="card">
              <h2>Dónde recoger</h2>
              <p>{order.pickup_address}</p>
              {(order.store_phone || order.seller_phone) && (
                <p>
                  <i className="fa-solid fa-phone" aria-hidden="true" /> {order.store_phone || order.seller_phone}
                </p>
              )}
            </section>
          )}
          <section className="card">
            <h2>Historial</h2>
            <ul className="event-list">
              {order.events.map((e, i) => (
                <li key={i}>
                  <strong>{e.status_label}</strong>
                  <span>{e.note}</span>
                  <small className="muted">{formatDate(e.created_at, true)}</small>
                </li>
              ))}
            </ul>
          </section>
          <div className="stack">
            {order.status !== "pendiente_pago" && order.status !== "cancelada" && (
              <Link to={`/ticket/${order.code}`} className="btn btn-ghost">
                <i className="fa-solid fa-receipt" aria-hidden="true" /> Ver ticket electrónico
              </Link>
            )}
            {can("pay") && (
              <Link to={`/checkout/${order.checkout_id}`} className="btn btn-accent">
                Pagar pedido
              </Link>
            )}
            {can("cancel") && (
              <button className="btn btn-ghost danger" onClick={() => setCancelOpen(true)}>
                Cancelar pedido
              </button>
            )}
            {isBuyer && order.status !== "pendiente_pago" && (
              <button className="link-btn danger" onClick={() => setReportOpen(true)}>
                <i className="fa-regular fa-flag" aria-hidden="true" /> Reportar un problema con este pedido
              </button>
            )}
          </div>
        </aside>
      </div>

      <ReportModal
        open={reportOpen}
        onClose={() => setReportOpen(false)}
        target={{ type: "user", id: order.seller_id, label: `al vendedor (pedido ${order.code})` }}
      />
      <Modal open={cancelOpen} onClose={() => setCancelOpen(false)} title="Cancelar pedido">
        <div className="stack">
          <p>
            {order.status === "pendiente_pago"
              ? "El pedido se cancelará y no se hará ningún cobro."
              : "Se hará un reembolso simulado y las piezas vuelven a estar disponibles."}
          </p>
          <textarea rows={3} placeholder="Motivo (opcional)" value={reason} onChange={(e) => setReason(e.target.value)} />
          <div className="row-end">
            <button className="btn btn-ghost" onClick={() => setCancelOpen(false)}>
              Volver
            </button>
            <button
              className="btn btn-danger"
              disabled={busy}
              onClick={async () => (await run(() => orderApi.cancel(order.code, reason), "Pedido cancelado.")) && setCancelOpen(false)}
            >
              Cancelar pedido
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
