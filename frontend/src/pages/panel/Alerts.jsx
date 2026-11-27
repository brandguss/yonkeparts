import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { alertApi } from "../../api/services";
import { EmptyState, Loader } from "../../components/common";
import { useToast } from "../../context/ToastContext";
import { formatDate } from "../../utils/format";

const LABELS = { q: "Busca", category: "Categoría", make: "Marca", model: "Modelo", year: "Año", condition: "Condición", state: "Estado", city: "Ciudad", price_min: "Desde $", price_max: "Hasta $", store: "Tienda", on_offer: "En oferta" };

/** Mis alertas de búsqueda. */
export default function Alerts() {
  const toast = useToast();
  const [alerts, setAlerts] = useState(null);
  const load = () => alertApi.list().then(setAlerts);
  useEffect(() => {
    load();
  }, []);

  const update = async (a, payload) => {
    try {
      await alertApi.update(a.id, payload);
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  const remove = async (a) => {
    if (!window.confirm(`¿Borrar la alerta «${a.name}»?`)) return;
    await alertApi.remove(a.id);
    load();
  };

  if (!alerts) return <Loader />;

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Mis alertas</h1>
          <p className="muted">Te avisamos cuando alguien publique una pieza que coincida.</p>
        </div>
        <Link to="/buscar" className="btn btn-accent">
          <i className="fa-solid fa-plus" aria-hidden="true" /> Nueva alerta desde el buscador
        </Link>
      </div>
      {alerts.length === 0 ? (
        <EmptyState icon="fa-bell" title="No tienes alertas" action={<Link to="/buscar" className="btn btn-dark">Ir al buscador</Link>}>
          Busca la pieza que necesitas, aplica filtros y toca «Crear alerta».
        </EmptyState>
      ) : (
        <div className="alert-list">
          {alerts.map((a) => (
            <article key={a.id} className={`alert-card ${a.is_active ? "" : "row-muted"}`}>
              <div className="alert-main">
                <strong>{a.name}</strong>
                <div className="row">
                  {Object.entries(a.params).map(([k, v]) => (
                    <span key={k} className="badge badge-muted">
                      {LABELS[k] || k}: {v}
                    </span>
                  ))}
                </div>
                <small className="muted">
                  {a.matches_count} coincidencia{a.matches_count !== 1 && "s"}
                  {a.last_match_at && ` · la última el ${formatDate(a.last_match_at)}`}
                </small>
              </div>
              <div className="alert-controls">
                <label className="check" title="Avisar por correo">
                  <span className="switch">
                    <input type="checkbox" checked={a.notify_email} onChange={() => update(a, { notify_email: !a.notify_email })} />
                    <span aria-hidden="true" />
                  </span>
                  Correo
                </label>
                <label className="check" title="Activa">
                  <span className="switch">
                    <input type="checkbox" checked={a.is_active} onChange={() => update(a, { is_active: !a.is_active })} />
                    <span aria-hidden="true" />
                  </span>
                  Activa
                </label>
                <Link to={`/buscar?${new URLSearchParams(a.params)}`} className="icon-btn" aria-label="Ver resultados">
                  <i className="fa-solid fa-magnifying-glass" aria-hidden="true" />
                </Link>
                <button className="icon-btn danger" onClick={() => remove(a)} aria-label="Borrar">
                  <i className="fa-regular fa-trash-can" aria-hidden="true" />
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
