/** Piezas compartidas del módulo de equipos: privilegios, métricas y asignación de pedidos. */
import { useEffect, useState } from "react";
import { errorMessage } from "../api/client";
import { orderApi } from "../api/services";
import { useToast } from "../context/ToastContext";

export const PERMISSIONS = [
  ["can_manage_orders", "Atender pedidos", "Alistar, marcar como listo y entregar pedidos de la tienda."],
  ["can_assign_orders", "Asignar pedidos", "Repartir pedidos entre el equipo y ver la carga de trabajo."],
  ["can_manage_parts", "Publicar piezas", "Publicar y editar piezas de la tienda."],
  ["can_cancel_orders", "Cancelar pedidos", "Cancelar pedidos y reembolsar al comprador."],
  ["can_view_finances", "Ver ganancias", "Ver ventas, comisiones y lo que recibe la tienda."],
];

/** Etiquetas cortas de lo que una persona puede hacer. */
export function PermissionTags({ member }) {
  const on = PERMISSIONS.filter(([key]) => member[key]);
  if (!on.length) return <small className="muted">Sin privilegios</small>;
  return (
    <ul className="perm-tags">
      {on.map(([key, label]) => (
        <li key={key} className={key === "can_view_finances" ? "perm-money" : ""}>
          {label}
        </li>
      ))}
    </ul>
  );
}

/** Pedidos en proceso y completados de una persona. */
export function WorkMetrics({ open = 0, month = 0, total = 0 }) {
  return (
    <dl className="work-metrics">
      <div>
        <dt>En proceso</dt>
        <dd className={open ? "busy" : ""}>{open}</dd>
      </div>
      <div>
        <dt>Este mes</dt>
        <dd>{month}</dd>
      </div>
      <div>
        <dt>Completados</dt>
        <dd>{total}</dd>
      </div>
    </dl>
  );
}

/**
 * Control de asignación de un pedido.
 * - Cualquiera que atiende pedidos puede tomarlo ("assign_self").
 * - Dueño o quien tiene "Asignar pedidos" puede elegir a otra persona ("assign").
 */
export function AssignControl({ order, onChange }) {
  const toast = useToast();
  const [people, setPeople] = useState(null);
  const [busy, setBusy] = useState(false);
  const canSelf = order.actions.includes("assign_self");
  const canOthers = order.actions.includes("assign");

  useEffect(() => {
    if (canOthers) orderApi.assignees(order.code).then(setPeople).catch(() => setPeople([]));
  }, [order.code, canOthers]);

  const assign = async (user) => {
    setBusy(true);
    try {
      const updated = await orderApi.assign(order.code, user);
      toast.success(updated.assigned_to_username ? `Asignado a ${updated.assigned_to_username}.` : "Pedido sin asignar.", user === "me" ? "take" : "success");
      onChange(updated);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (!canSelf && !canOthers) {
    return order.assigned_to_username ? (
      <p className="assignee-line">
        <i className="fa-solid fa-user-tag" aria-hidden="true" /> Atiende: <strong>{order.assigned_to_username}</strong>
      </p>
    ) : null;
  }

  return (
    <section className="card assign-card">
      <h2>¿Quién lo atiende?</h2>
      <p className="assignee-line">
        <i className="fa-solid fa-user-tag" aria-hidden="true" />{" "}
        {order.assigned_to_username ? (
          <>Asignado a <strong>{order.assigned_to_username}</strong></>
        ) : (
          <span className="muted">Nadie lo ha tomado todavía.</span>
        )}
      </p>
      <div className="row wrap">
        {canSelf && (
          <button className="btn btn-accent" disabled={busy} onClick={() => assign("me")}>
            <i className="fa-solid fa-hand" aria-hidden="true" /> Tomar pedido
          </button>
        )}
        {canOthers && people && (
          <select
            aria-label="Asignar a"
            value={people.find((p) => p.username === order.assigned_to_username)?.id || ""}
            disabled={busy}
            onChange={(e) => assign(e.target.value || null)}
          >
            <option value="">Sin asignar</option>
            {people.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
                {p.name !== p.username ? ` (@${p.username})` : ""}
              </option>
            ))}
          </select>
        )}
      </div>
    </section>
  );
}
