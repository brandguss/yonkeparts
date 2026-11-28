/**
 * Una sola bandeja de pedidos (antes eran «Ventas protegidas», «Pedidos de tiendas» y los asignados en
 * «Donde trabajo»). Muestra solo las vistas que le aplican al usuario.
 */
import { useSearchParams } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import Sales from "./Sales";
import StoreOrders from "./StoreOrders";

export default function Orders() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const hasTeamBoard = user.stores_count > 0 || user.work_count > 0;
  const views = [
    ["ventas", "Mis ventas", "fa-cash-register"],
    ...(hasTeamBoard ? [["tiendas", user.stores_count > 0 ? "Tiendas y equipo" : "Tiendas donde trabajo", "fa-store"]] : []),
  ];
  // Con tienda, la vista por defecto es el tablero del equipo (incluye sus ventas)
  const view = params.get("vista") || (hasTeamBoard ? "tiendas" : "ventas");

  return (
    <div className="stack">
      <h1>Pedidos</h1>
      {views.length > 1 && (
        <div className="tabs" role="tablist" aria-label="Tipo de pedidos">
          {views.map(([key, label, icon]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={view === key}
              className={view === key ? "active" : ""}
              onClick={() => setParams({ vista: key })}
            >
              <i className={`fa-solid ${icon}`} aria-hidden="true" /> {label}
            </button>
          ))}
        </div>
      )}
      {view === "tiendas" && hasTeamBoard ? <StoreOrders embedded /> : <Sales embedded />}
    </div>
  );
}
