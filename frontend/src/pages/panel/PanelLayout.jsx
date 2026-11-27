import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";

const LINKS = [
  ["/panel", "fa-gauge", "Resumen", true],
  ["/panel/publicar", "fa-plus", "Publicar pieza"],
  ["/panel/piezas", "fa-boxes-stacked", "Mis piezas"],
  ["/panel/ventas", "fa-cash-register", "Mis ventas"],
  ["/panel/tiendas", "fa-store", "Mis tiendas"],
  ["/panel/ofertas", "fa-tags", "Mis ofertas"],
  ["/panel/plan", "fa-bolt", "Mi plan"],
  ["/panel/favoritos", "fa-heart", "Favoritos"],
  ["/panel/direcciones", "fa-location-dot", "Direcciones"],
  ["/panel/perfil", "fa-user-gear", "Mi perfil"],
];

export default function PanelLayout() {
  const { user } = useAuth();
  return (
    <div className="container dashboard">
      <aside className="side-nav" aria-label="Mi panel">
        <p className="side-nav-user">
          <strong>{user.first_name || user.username}</strong>
          <small>@{user.username}</small>
        </p>
        {LINKS.map(([to, icon, label, end]) => (
          <NavLink key={to} to={to} end={end}>
            <i className={`fa-solid ${icon}`} aria-hidden="true" /> {label}
          </NavLink>
        ))}
        <NavLink to="/mis-compras">
          <i className="fa-solid fa-bag-shopping" aria-hidden="true" /> Mis compras
        </NavLink>
      </aside>
      <section className="dashboard-content">
        <Outlet />
      </section>
    </div>
  );
}
