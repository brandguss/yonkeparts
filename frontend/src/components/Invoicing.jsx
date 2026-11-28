/** Facturación en «Mi plan»: datos fiscales y factura de cada pago (PDF/XML, pedir o reintentar). */
import { useState } from "react";
import { errorMessage } from "../api/client";
import { billingApi } from "../api/services";
import { useToast } from "../context/ToastContext";
import { Field } from "./common";

const EMPTY = { rfc: "", legal_name: "", tax_regime: "", zip_code: "", email: "", auto_invoice: true };

export function FiscalForm({ fiscal, regimes, testMode, onSaved }) {
  const toast = useToast();
  const [editing, setEditing] = useState(!fiscal);
  const [form, setForm] = useState(fiscal || EMPTY);
  const [busy, setBusy] = useState(false);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const saved = await billingApi.saveFiscal(form);
      setForm(saved);
      setEditing(false);
      onSaved(saved);
      toast.success("Datos fiscales guardados.");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="card stack">
      <div className="row-between">
        <h2>Datos de facturación</h2>
        {fiscal && !editing && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setEditing(true)}>
            <i className="fa-solid fa-pen" aria-hidden="true" /> Editar
          </button>
        )}
      </div>
      {testMode && (
        <p className="note-box small">
          <i className="fa-solid fa-flask" aria-hidden="true" /> Modo de prueba: las facturas se generan sin validez fiscal.
        </p>
      )}
      {!editing ? (
        <dl className="fiscal-summary">
          <div><dt>RFC</dt><dd>{fiscal.rfc}</dd></div>
          <div><dt>Razón social</dt><dd>{fiscal.legal_name}</dd></div>
          <div><dt>Régimen</dt><dd>{fiscal.regime_label}</dd></div>
          <div><dt>C.P. fiscal</dt><dd>{fiscal.zip_code}</dd></div>
          <div><dt>Facturar</dt><dd>{fiscal.auto_invoice ? "Cada pago, automáticamente" : "Solo cuando la pida"}</dd></div>
        </dl>
      ) : (
        <form className="stack" onSubmit={save}>
          <p className="muted small">Cópialos de tu Constancia de Situación Fiscal (SAT). Los usamos solo para tus facturas.</p>
          <div className="grid-2">
            <Field label="RFC" htmlFor="fx-rfc">
              <input id="fx-rfc" value={form.rfc} onChange={set("rfc")} maxLength={13} autoCapitalize="characters" required />
            </Field>
            <Field label="Código postal fiscal" htmlFor="fx-zip">
              <input id="fx-zip" value={form.zip_code} onChange={set("zip_code")} inputMode="numeric" maxLength={5} required />
            </Field>
          </div>
          <Field label="Razón social o nombre" htmlFor="fx-name" hint="Sin «S.A. de C.V.»: así lo pide la factura 4.0.">
            <input id="fx-name" value={form.legal_name} onChange={set("legal_name")} required />
          </Field>
          <Field label="Régimen fiscal" htmlFor="fx-regime">
            <select id="fx-regime" value={form.tax_regime} onChange={set("tax_regime")} required>
              <option value="">Elige tu régimen</option>
              {regimes.map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
          </Field>
          <Field label="Correo para recibir las facturas (opcional)" htmlFor="fx-email">
            <input id="fx-email" type="email" value={form.email} onChange={set("email")} placeholder="El de tu cuenta" />
          </Field>
          <label className="check">
            <input type="checkbox" checked={form.auto_invoice} onChange={set("auto_invoice")} /> Facturar automáticamente cada pago
          </label>
          <div className="row-end">
            {fiscal && (
              <button type="button" className="btn btn-ghost" onClick={() => { setForm(fiscal); setEditing(false); }}>
                Cancelar
              </button>
            )}
            <button className="btn btn-accent" disabled={busy}>{busy ? "Guardando…" : "Guardar datos fiscales"}</button>
          </div>
        </form>
      )}
    </section>
  );
}

/** Celda de la tabla de pagos: descargar, pedir o reintentar la factura. */
export function InvoiceCell({ charge, hasFiscal, onUpdated }) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const inv = charge.invoice;

  const request = async () => {
    setBusy(true);
    try {
      onUpdated(await billingApi.invoice(charge.id));
      toast.success("Factura lista.");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };
  const download = (kind) => billingApi.downloadInvoice(inv.id, kind).catch((err) => toast.error(errorMessage(err)));

  if (inv?.status === "emitida") {
    return (
      <span className="invoice-actions">
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => download("pdf")}>
          <i className="fa-solid fa-file-pdf" aria-hidden="true" /> PDF
        </button>
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => download("xml")}>
          <i className="fa-solid fa-file-code" aria-hidden="true" /> XML
        </button>
      </span>
    );
  }
  if (inv?.status === "cancelada") return <span className="muted small">Factura cancelada (reembolso)</span>;
  if (!charge.can_invoice) return null;
  if (!hasFiscal) return <span className="muted small">Guarda tus datos fiscales para facturar</span>;
  return (
    <span className="invoice-actions">
      {inv?.status === "error" && <small className="invoice-error" title={inv.error}>No se timbró</small>}
      <button type="button" className="btn btn-light btn-sm" disabled={busy} onClick={request}>
        {busy ? "Timbrando…" : inv?.status === "error" ? "Reintentar" : "Pedir factura"}
      </button>
    </span>
  );
}
