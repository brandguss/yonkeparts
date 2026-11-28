/**
 * Inventario al día:
 * - SoldOutsideModal: «Vendí por fuera» (WhatsApp, teléfono, en el local). Descuenta existencia,
 *   y si indicas al comprador, le pide confirmar para que pueda calificarte. Se puede deshacer.
 * - AvailabilityCheck: «¿Sigue disponible?» con respuesta de un clic.
 */
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../api/client";
import { directSaleApi } from "../api/services";
import { useToast } from "../context/ToastContext";
import { formatMoney } from "../utils/format";
import { Field, Modal } from "./common";
import MoneyInput from "./MoneyInput";

/**
 * product = { kind: "part" | "bundle", id, title, stock, price }
 * onDone() se llama al registrar o deshacer, para recargar la lista.
 */
export function SoldOutsideModal({ product, onClose, onDone }) {
  const toast = useToast();
  const [form, setForm] = useState({ quantity: 1, price: "", buyer: "", note: "" });
  const [withBuyer, setWithBuyer] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [sale, setSale] = useState(null); // Registro hecho: se muestra el resumen con «Deshacer»

  useEffect(() => {
    if (product) {
      setForm({ quantity: 1, price: String(Number(product.price) || ""), buyer: "", note: "" });
      setWithBuyer(false);
      setError("");
      setSale(null);
    }
  }, [product]);

  if (!product) return null;
  const stock = Number(product.stock) || 0;
  const left = stock - form.quantity;

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const saved = await directSaleApi.create({
        [product.kind]: product.id,
        quantity: form.quantity,
        unit_price: form.price || undefined,
        buyer: withBuyer ? form.buyer : "",
        note: form.note,
      });
      setSale(saved);
      toast.success(left > 0 ? `Venta registrada. Te quedan ${left}.` : "Venta registrada. Se marcó como vendida.", "complete");
      onDone?.();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const undo = async () => {
    setBusy(true);
    try {
      await directSaleApi.undo(sale.id);
      toast.success("Registro deshecho. La existencia regresó.");
      onDone?.();
      onClose();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open onClose={onClose} title={sale ? "Venta registrada" : "Vendí por fuera"}>
      {sale ? (
        <div className="stack sold-done">
          <div className="confirm-icon ok" aria-hidden="true">
            <i className="fa-solid fa-handshake" />
          </div>
          <p>
            <strong>{sale.quantity} × {sale.title}</strong> por {formatMoney(sale.total)}.
            {left > 0 ? ` Te quedan ${left} en existencia.` : " Ya no aparece en el catálogo."}
          </p>
          {sale.buyer_username && (
            <p className="muted small">
              Le preguntamos a @{sale.buyer_username} si confirma la compra. Si dice que sí, podrá calificarte.
            </p>
          )}
          <div className="row-end">
            <button className="btn btn-ghost" disabled={busy} onClick={undo}>
              <i className="fa-solid fa-rotate-left" aria-hidden="true" /> Deshacer
            </button>
            <button className="btn btn-dark" onClick={onClose}>Listo</button>
          </div>
        </div>
      ) : (
        <form className="stack" onSubmit={submit}>
          <p className="muted">
            Para cuando cerraste el trato por WhatsApp, teléfono o en tu local. No se cobra nada: solo se descuenta de tu existencia
            para que nadie pregunte por algo que ya no tienes.
          </p>
          <p className="sold-product">
            <i className={`fa-solid ${product.kind === "bundle" ? "fa-boxes-packing" : "fa-box"}`} aria-hidden="true" /> <strong>{product.title}</strong>
          </p>
          <div className="grid-2">
            <Field label="¿Cuántas vendiste?" htmlFor="so-qty" hint={`Tienes ${stock}. ${left > 0 ? `Quedarán ${left}.` : "Se marcará como vendida."}`}>
              <div className="stepper">
                <button type="button" onClick={() => setForm({ ...form, quantity: Math.max(1, form.quantity - 1) })} aria-label="Menos" disabled={form.quantity <= 1}>
                  <i className="fa-solid fa-minus" aria-hidden="true" />
                </button>
                <input
                  id="so-qty"
                  type="number"
                  min={1}
                  max={stock}
                  value={form.quantity}
                  onChange={(e) => setForm({ ...form, quantity: Math.min(stock, Math.max(1, Number(e.target.value) || 1)) })}
                />
                <button type="button" onClick={() => setForm({ ...form, quantity: Math.min(stock, form.quantity + 1) })} aria-label="Más" disabled={form.quantity >= stock}>
                  <i className="fa-solid fa-plus" aria-hidden="true" />
                </button>
              </div>
            </Field>
            <Field label="¿A cuánto, cada una?" htmlFor="so-price" optional hint="Solo para tus estadísticas. Nadie más lo ve.">
              <MoneyInput id="so-price" value={form.price} onValue={(price) => setForm({ ...form, price })} />
            </Field>
          </div>

          <label className="check">
            <input type="checkbox" checked={withBuyer} onChange={(e) => setWithBuyer(e.target.checked)} />
            <span>
              Se la vendí a alguien con cuenta en YonkeParts <small className="muted">(así puede calificarte)</small>
            </span>
          </label>
          {withBuyer && (
            <Field label="Usuario o correo del comprador" htmlFor="so-buyer" hint="Le llegará un aviso para confirmar la compra.">
              <input id="so-buyer" value={form.buyer} onChange={(e) => setForm({ ...form, buyer: e.target.value })} placeholder="@usuario o correo" autoComplete="off" required />
            </Field>
          )}
          <Field label="Nota" htmlFor="so-note" optional>
            <input id="so-note" value={form.note} maxLength={200} onChange={(e) => setForm({ ...form, note: e.target.value })} placeholder="Ej. pagó en efectivo, se llevó el arnés" />
          </Field>
          {error && <p className="form-error" role="alert">{error}</p>}
          <div className="row-end">
            <button type="button" className="btn btn-ghost" onClick={onClose}>Cancelar</button>
            <button className="btn btn-accent" disabled={busy || stock < 1}>
              {busy ? "Registrando…" : "Registrar venta"}
            </button>
          </div>
        </form>
      )}
    </Modal>
  );
}

/** Tarjeta «¿Sigue disponible?» con tres respuestas de un clic. */
export function AvailabilityCheck({ part, onSold, onDone }) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);

  const stillAvailable = async () => {
    setBusy(true);
    try {
      const res = await directSaleApi.stillAvailable(part.id);
      toast.success(res.status === "activa" && part.auto_paused ? "¡Listo! La pieza volvió a publicarse." : "¡Gracias! Seguimos mostrándola.");
      onDone?.();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={`availability-check ${part.auto_paused ? "paused" : ""}`}>
      <div className="order-thumb">{part.main_image ? <img src={part.main_image} alt="" /> : <i className="fa-solid fa-box" aria-hidden="true" />}</div>
      <div className="grow">
        <strong>{part.title}</strong>
        <small className="muted">
          {part.auto_paused ? "La pausamos porque no confirmaste si seguía disponible." : "¿Sigue disponible? Responde para mantener tu catálogo al día."}
        </small>
      </div>
      <div className="row wrap">
        <button className="btn btn-dark btn-sm" disabled={busy} onClick={stillAvailable}>
          <i className="fa-solid fa-check" aria-hidden="true" /> {part.auto_paused ? "Sigue disponible, reactivar" : "Sigue disponible"}
        </button>
        <button className="btn btn-accent btn-sm" disabled={busy} onClick={() => onSold(part)}>
          <i className="fa-solid fa-handshake" aria-hidden="true" /> Se vendió
        </button>
        <Link to={`/panel/piezas/${part.id}/editar`} className="btn btn-ghost btn-sm">
          Editar
        </Link>
      </div>
    </div>
  );
}

/** Convierte una pieza o paquete de la API al formato del modal. */
export const asSoldProduct = (item, kind = "part") => ({
  kind,
  id: item.id,
  title: item.title,
  stock: kind === "part" ? item.stock : item.available_quantity,
  price: kind === "part" ? item.final_price : item.price,
});
