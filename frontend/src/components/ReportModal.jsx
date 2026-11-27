import { useState } from "react";
import { errorMessage } from "../api/client";
import { reportApi } from "../api/services";
import { useToast } from "../context/ToastContext";
import { Field, Modal } from "./common";

const REASONS = [
  ["fraude", "Posible fraude"],
  ["pieza_falsa", "Pieza falsa o robada"],
  ["info_enganosa", "Información engañosa"],
  ["inapropiado", "Contenido inapropiado"],
  ["spam", "Spam"],
  ["otro", "Otro"],
];

/** target: { type: "part"|"store"|"user"|"review", id, label } */
export default function ReportModal({ open, onClose, target }) {
  const toast = useToast();
  const [reason, setReason] = useState("fraude");
  const [description, setDescription] = useState("");
  const [sending, setSending] = useState(false);

  const field = { part: "part", store: "store", user: "reported_user", review: "review", vehicle: "vehicle" }[target?.type];

  const submit = async (e) => {
    e.preventDefault();
    setSending(true);
    try {
      await reportApi.create({ target_type: target.type, [field]: target.id, reason, description });
      toast.success("Reporte enviado. El equipo de YonkeParts lo revisará.");
      setDescription("");
      onClose();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setSending(false);
    }
  };

  return (
    <Modal open={open} onClose={onClose} title={`Reportar ${target?.label || ""}`}>
      <form onSubmit={submit} className="stack">
        <Field label="Motivo" htmlFor="reason">
          <select id="reason" value={reason} onChange={(e) => setReason(e.target.value)}>
            {REASONS.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Cuéntanos qué pasó" htmlFor="desc" optional>
          <textarea id="desc" rows={4} maxLength={1000} value={description} onChange={(e) => setDescription(e.target.value)} />
        </Field>
        <div className="row-end">
          <button type="button" className="btn btn-ghost" onClick={onClose}>
            Cancelar
          </button>
          <button className="btn btn-danger" disabled={sending}>
            {sending ? "Enviando…" : "Enviar reporte"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
