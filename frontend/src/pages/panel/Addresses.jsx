import { useEffect, useState } from "react";
import { errorMessage } from "../../api/client";
import { addressApi } from "../../api/services";
import AddressForm from "../../components/AddressForm";
import { EmptyState, Loader, Modal } from "../../components/common";
import { useToast } from "../../context/ToastContext";

export default function Addresses() {
  const toast = useToast();
  const [list, setList] = useState(null);
  const [editing, setEditing] = useState(undefined);

  const load = () => addressApi.list().then(setList);
  useEffect(() => {
    load();
  }, []);

  const remove = async (a) => {
    if (!window.confirm(`¿Eliminar «${a.label}»? Las piezas que la usan quedarán sin ubicación.`)) return;
    try {
      await addressApi.remove(a.id);
      toast.success("Dirección eliminada.");
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  if (!list) return <Loader />;

  return (
    <div className="stack">
      <div className="page-head">
        <h1>Mis direcciones</h1>
        <button className="btn btn-accent" onClick={() => setEditing(null)}>
          <i className="fa-solid fa-plus" aria-hidden="true" /> Nueva dirección
        </button>
      </div>
      {list.length === 0 ? (
        <EmptyState icon="fa-map-location-dot" title="No tienes direcciones guardadas">
          Guarda dónde tienes tus piezas y elígelas con un clic al publicar.
        </EmptyState>
      ) : (
        <div className="address-list">
          {list.map((a) => (
            <article key={a.id} className="address-card">
              <i className="fa-solid fa-location-dot" aria-hidden="true" />
              <div>
                <strong>{a.label}</strong>
                <p>{a.full_text}</p>
              </div>
              <div className="row-actions">
                <button className="icon-btn" onClick={() => setEditing(a)} aria-label="Editar">
                  <i className="fa-solid fa-pen" aria-hidden="true" />
                </button>
                <button className="icon-btn danger" onClick={() => remove(a)} aria-label="Eliminar">
                  <i className="fa-regular fa-trash-can" aria-hidden="true" />
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
      <Modal open={editing !== undefined} onClose={() => setEditing(undefined)} title={editing ? "Editar dirección" : "Nueva dirección"}>
        {editing !== undefined && (
          <AddressForm
            initial={editing}
            onCancel={() => setEditing(undefined)}
            onSaved={() => {
              setEditing(undefined);
              load();
            }}
          />
        )}
      </Modal>
    </div>
  );
}
