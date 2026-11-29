import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { panelApi } from "../../api/services";
import { EmptyState, Field, Loader, Modal, Pagination, StatusBadge } from "../../components/common";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { timeAgo } from "../../utils/format";

const ACTIONS = {
  // Pausar por moderación: el vendedor no puede reactivarla; «Reactivar» la libera si el reporte no procedía
  part: [["pause_part", "Pausar la publicación"], ["restore_part", "Reactivar la publicación"]],
  review: [["hide_review", "Ocultar la calificación"]],
  store: [["deactivate_store", "Desactivar la tienda"]],
  vehicle: [["pause_vehicle", "Pausar el anuncio"], ["restore_vehicle", "Reactivar el anuncio"]],
  user: [],
};

export default function AdminReports() {
  const { user } = useAuth();
  const toast = useToast();
  const [status, setStatus] = useState("abierto");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [selected, setSelected] = useState(null);
  const [form, setForm] = useState({ status: "resuelto", action: "none", note: "" });

  const load = () => panelApi.reports({ status: status || undefined, page }).then(setData);
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status, page]);

  const open = (report) => {
    setSelected(report);
    setForm({ status: "resuelto", action: "none", note: "" });
  };

  const resolve = async (e) => {
    e.preventDefault();
    try {
      await panelApi.resolveReport(selected.id, form);
      toast.success("Reporte actualizado.");
      setSelected(null);
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  const targetLink = (r) => (r.part ? `/partes/${r.part}` : null);
  const actions = selected
    ? [["none", "Sin sanción"], ...ACTIONS[selected.target_type], ...(user.is_admin ? [["suspend_user", "Suspender al usuario responsable"]] : [])]
    : [];

  return (
    <div className="stack">
      <h1>Reportes</h1>
      <div className="tabs">
        {[["abierto", "Abiertos"], ["en_revision", "En revisión"], ["resuelto", "Resueltos"], ["descartado", "Descartados"], ["", "Todos"]].map(([v, l]) => (
          <button key={v} className={status === v ? "active" : ""} onClick={() => { setStatus(v); setPage(1); }}>{l}</button>
        ))}
      </div>
      {!data ? (
        <Loader />
      ) : data.results.length === 0 ? (
        <EmptyState icon="fa-flag-checkered" title="No hay reportes en esta bandeja" />
      ) : (
        <>
          <div className="report-list">
            {data.results.map((r) => (
              <article key={r.id} className="report-card">
                <div className="report-head">
                  <StatusBadge status={r.status} label={r.status_label} />
                  <strong>{r.reason_label}</strong>
                  <small className="muted">por {r.reporter_username}, {timeAgo(r.created_at)}</small>
                </div>
                <p>
                  {targetLink(r) ? <Link to={targetLink(r)}>{r.target_label}</Link> : r.target_label}
                </p>
                {r.description && <blockquote>{r.description}</blockquote>}
                {r.resolution_note && <p className="muted small">Resolución ({r.resolved_by_username}): {r.resolution_note}</p>}
                {["abierto", "en_revision"].includes(r.status) && (
                  <button className="btn btn-dark btn-sm" onClick={() => open(r)}>Revisar</button>
                )}
              </article>
            ))}
          </div>
          <Pagination page={page} count={data.count} onChange={setPage} />
        </>
      )}

      <Modal open={!!selected} onClose={() => setSelected(null)} title="Resolver reporte">
        {selected && (
          <form onSubmit={resolve} className="stack">
            <p>{selected.target_label}</p>
            <Field label="Decisión" htmlFor="r-status">
              <select id="r-status" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                <option value="resuelto">Resuelto (procede)</option>
                <option value="descartado">Descartado (no procede)</option>
                <option value="en_revision">Dejar en revisión</option>
              </select>
            </Field>
            <Field label="Acción" htmlFor="r-action">
              <select id="r-action" value={form.action} onChange={(e) => setForm({ ...form, action: e.target.value })}>
                {actions.map(([v, l]) => (
                  <option key={v} value={v}>{l}</option>
                ))}
              </select>
            </Field>
            <Field label="Nota interna" htmlFor="r-note" optional>
              <textarea id="r-note" rows={3} maxLength={300} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} />
            </Field>
            <div className="row-end">
              <button type="button" className="btn btn-ghost" onClick={() => setSelected(null)}>Cancelar</button>
              <button className="btn btn-dark">Guardar decisión</button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
