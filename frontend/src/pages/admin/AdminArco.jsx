import { useEffect, useState } from "react";
import { errorMessage } from "../../api/client";
import { panelApi } from "../../api/services";
import { EmptyState, Field, Loader, Modal } from "../../components/common";
import { useToast } from "../../context/ToastContext";
import { formatDate } from "../../utils/format";

/** Bandeja de solicitudes ARCO con su fecha límite legal (20 días hábiles). */
export default function AdminArco() {
  const toast = useToast();
  const [status, setStatus] = useState("recibida");
  const [data, setData] = useState(null);
  const [selected, setSelected] = useState(null);
  const [form, setForm] = useState({ status: "atendida", response: "", anonymize: false });

  const load = () => panelApi.arco({ status: status || undefined }).then(setData);
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status]);

  const open = (r) => {
    setSelected(r);
    setForm({ status: "atendida", response: "", anonymize: false });
  };

  const respond = async (e) => {
    e.preventDefault();
    if (form.anonymize && !window.confirm("Se eliminarán los datos personales de esta cuenta y se cerrará. Esta acción no se puede deshacer. ¿Continuar?")) return;
    try {
      await panelApi.respondArco(selected.id, form);
      toast.success("Solicitud actualizada. Envía la respuesta al correo del titular.");
      setSelected(null);
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  return (
    <div className="stack">
      <h1>Solicitudes ARCO</h1>
      <p className="muted">
        La ley da 20 días hábiles para responder y 15 días hábiles más para hacer efectivo el derecho. Las solicitudes vencidas
        aparecen en rojo.
      </p>
      <div className="tabs">
        {[["recibida", "Recibidas"], ["en_proceso", "En proceso"], ["atendida", "Atendidas"], ["improcedente", "Improcedentes"], ["", "Todas"]].map(([v, l]) => (
          <button key={v} className={status === v ? "active" : ""} onClick={() => setStatus(v)}>
            {l}
          </button>
        ))}
      </div>
      {!data ? (
        <Loader />
      ) : data.results.length === 0 ? (
        <EmptyState icon="fa-user-shield" title="No hay solicitudes en esta bandeja" />
      ) : (
        <div className="report-list">
          {data.results.map((r) => (
            <article key={r.id} className={`report-card ${r.is_overdue ? "overdue" : ""}`}>
              <div className="report-head">
                <strong>{r.folio}</strong>
                <span className="badge badge-teal">{r.right_label}</span>
                <span className="badge badge-muted">{r.status_label}</span>
                <small className={r.is_overdue ? "error-text" : "muted"}>Límite: {formatDate(r.due_date)}</small>
              </div>
              <p>
                {r.full_name} · {r.email} {r.username ? `· cuenta @${r.username}` : "· sin cuenta (verificar identidad)"}
              </p>
              <blockquote>{r.description}</blockquote>
              {r.response && (
                <p className="muted small">
                  Respuesta ({r.resolved_by_username}, {formatDate(r.resolved_at)}): {r.response}
                </p>
              )}
              {["recibida", "en_proceso"].includes(r.status) && (
                <button className="btn btn-dark btn-sm" onClick={() => open(r)}>
                  Responder
                </button>
              )}
            </article>
          ))}
        </div>
      )}

      <Modal open={!!selected} onClose={() => setSelected(null)} title={selected ? `Responder ${selected.folio}` : ""}>
        {selected && (
          <form className="stack" onSubmit={respond}>
            <Field label="Decisión" htmlFor="arco-status">
              <select id="arco-status" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                <option value="en_proceso">En proceso (pedir identificación o más datos)</option>
                <option value="atendida">Atendida (procede)</option>
                <option value="improcedente">Improcedente (explica el motivo)</option>
              </select>
            </Field>
            <Field label="Respuesta para el titular" htmlFor="arco-resp" hint="Se muestra en su perfil; envíala también a su correo.">
              <textarea id="arco-resp" rows={5} value={form.response} onChange={(e) => setForm({ ...form, response: e.target.value })} />
            </Field>
            {selected.right === "cancelacion" && selected.username && form.status === "atendida" && (
              <label className="check consent-check">
                <input type="checkbox" checked={form.anonymize} onChange={(e) => setForm({ ...form, anonymize: e.target.checked })} />
                <span>Eliminar los datos personales y cerrar la cuenta @{selected.username} ahora.</span>
              </label>
            )}
            <div className="row-end">
              <button type="button" className="btn btn-ghost" onClick={() => setSelected(null)}>
                Cancelar
              </button>
              <button className="btn btn-dark">Guardar</button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
