import { useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { garageApi } from "../../api/services";
import { EmptyState, Loader, Modal } from "../../components/common";
import { VehicleForm, useGarage } from "../../components/garage";
import { useToast } from "../../context/ToastContext";

/** Mi garage: autos del usuario para buscar piezas compatibles. */
export default function Garage() {
  const toast = useToast();
  const { vehicles, reload } = useGarage();
  const [editing, setEditing] = useState(undefined);

  const remove = async (v) => {
    if (!window.confirm(`¿Quitar ${v.label} de tu garage?`)) return;
    try {
      await garageApi.remove(v.id);
      toast.success("Auto quitado de tu garage.");
      reload();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  const makePrimary = async (v) => {
    await garageApi.primary(v.id);
    toast.success(`${v.label} ahora es tu auto principal.`);
    reload();
  };

  if (vehicles === null) return <Loader />;

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Mi garage</h1>
          <p className="muted">Guarda tus autos y busca piezas compatibles con un clic.</p>
        </div>
        <button className="btn btn-accent" onClick={() => setEditing(null)}>
          <i className="fa-solid fa-plus" aria-hidden="true" /> Agregar auto
        </button>
      </div>

      {vehicles.length === 0 ? (
        <EmptyState icon="fa-car-side" title="Tu garage está vacío" action={<button className="btn btn-dark" onClick={() => setEditing(null)}>Agregar mi primer auto</button>}>
          Agrega tu carro y te mostraremos qué piezas le quedan.
        </EmptyState>
      ) : (
        <div className="garage-grid">
          {vehicles.map((v, i) => (
            <article key={v.id} className={`garage-card grid-item ${v.is_primary ? "primary" : ""}`} style={{ "--i": i }}>
              <div className="garage-photo" style={v.photo ? { backgroundImage: `url(${v.photo})` } : undefined}>
                {!v.photo && <i className="fa-solid fa-car-side" aria-hidden="true" />}
                {v.is_primary && (
                  <span className="boost-chip">
                    <i className="fa-solid fa-star" aria-hidden="true" /> Principal
                  </span>
                )}
              </div>
              <div className="garage-body">
                <h3>{v.label}</h3>
                <p className="muted">
                  {v.make_detail.name} {v.model} {v.year}
                  {v.version && ` · ${v.version}`}
                  {v.engine && ` · ${v.engine}`}
                </p>
                {v.vin && (
                  <small className="muted">
                    <i className="fa-solid fa-lock" aria-hidden="true" /> NIV guardado (privado)
                  </small>
                )}
                <Link to={`/buscar?${new URLSearchParams(v.search_params)}`} className="btn btn-dark btn-block">
                  <i className="fa-solid fa-magnifying-glass" aria-hidden="true" /> Buscar piezas para este auto
                </Link>
                <div className="row-actions">
                  {!v.is_primary && (
                    <button className="icon-btn" onClick={() => makePrimary(v)} title="Hacer principal" aria-label="Hacer principal">
                      <i className="fa-regular fa-star" aria-hidden="true" />
                    </button>
                  )}
                  <button className="icon-btn" onClick={() => setEditing(v)} aria-label="Editar">
                    <i className="fa-solid fa-pen" aria-hidden="true" />
                  </button>
                  <button className="icon-btn danger" onClick={() => remove(v)} aria-label="Quitar">
                    <i className="fa-regular fa-trash-can" aria-hidden="true" />
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      <Modal open={editing !== undefined} onClose={() => setEditing(undefined)} title={editing ? `Editar ${editing.label}` : "Agregar auto"}>
        {editing !== undefined && (
          <VehicleForm
            vehicle={editing}
            onCancel={() => setEditing(undefined)}
            onSaved={() => {
              setEditing(undefined);
              reload();
            }}
          />
        )}
      </Modal>
    </div>
  );
}
