import { useState } from "react";
import { errorMessage, fieldErrors } from "../api/client";
import { addressApi } from "../api/services";
import { useToast } from "../context/ToastContext";
import useMeta from "../utils/useMeta";
import { Field } from "./common";

const EMPTY = { label: "", state: "", city: "", neighborhood: "", street: "", postal_code: "", references: "" };

/** Alta/edición de dirección. onSaved(address) recibe la dirección guardada. */
export default function AddressForm({ initial, onSaved, onCancel, compact }) {
  const meta = useMeta();
  const toast = useToast();
  const [form, setForm] = useState({ ...EMPTY, ...(initial || {}) });
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    setSaving(true);
    setErrors({});
    try {
      const payload = { ...form, label: form.label || "Principal" };
      const saved = initial?.id ? await addressApi.update(initial.id, payload) : await addressApi.create(payload);
      toast.success("Dirección guardada.");
      onSaved?.(saved);
    } catch (err) {
      setErrors(fieldErrors(err));
      toast.error(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    // div en lugar de form para poder usarlo dentro de otro formulario (asistente de publicación)
    <div className={`address-form ${compact ? "compact" : ""}`}>
      <div className="grid-2">
        <Field label="Nombre de la dirección" htmlFor="a-label" hint="Ej. Yonke, Taller, Casa" error={errors.label}>
          <input id="a-label" value={form.label} onChange={set("label")} maxLength={60} />
        </Field>
        <Field label="Estado" htmlFor="a-state" error={errors.state}>
          <select id="a-state" value={form.state} onChange={set("state")} required>
            <option value="">Selecciona</option>
            {meta?.states.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </Field>
        <Field label="Ciudad o municipio" htmlFor="a-city" error={errors.city}>
          <input id="a-city" value={form.city} onChange={set("city")} required />
        </Field>
        <Field label="Colonia" htmlFor="a-col" optional error={errors.neighborhood}>
          <input id="a-col" value={form.neighborhood} onChange={set("neighborhood")} />
        </Field>
        <Field label="Calle y número" htmlFor="a-street" optional error={errors.street} hint="Solo la ve quien compra tu pieza.">
          <input id="a-street" value={form.street} onChange={set("street")} />
        </Field>
        <Field label="Código postal" htmlFor="a-cp" optional error={errors.postal_code}>
          <input id="a-cp" inputMode="numeric" maxLength={5} value={form.postal_code} onChange={(e) => setForm({ ...form, postal_code: e.target.value.replace(/\D/g, "") })} />
        </Field>
      </div>
      {!compact && (
        <Field label="Referencias" htmlFor="a-ref" optional>
          <input id="a-ref" value={form.references} onChange={set("references")} placeholder="Portón negro, frente a la gasolinera…" />
        </Field>
      )}
      <div className="row-end">
        {onCancel && (
          <button type="button" className="btn btn-ghost" onClick={onCancel}>
            Cancelar
          </button>
        )}
        <button type="button" className="btn btn-dark" onClick={submit} disabled={saving || !form.state || !form.city}>
          {saving ? "Guardando…" : "Guardar dirección"}
        </button>
      </div>
    </div>
  );
}
