import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";

const LINKS = [
  ["/panel", "fa-gauge", "Resumen", true],
  ["/panel/publicar", "fa-plus", "Publicar pieza"],
  ["/panel/piezas", "fa-boxes-stacked", "Mis piezas"],
  ["/panel/paquetes", "fa-boxes-packing", "Mis paquetes"],
  ["/panel/estadisticas", "fa-chart-column", "Estadísticas"],
  ["/panel/anuncios", "fa-bullhorn", "Mis anuncios"],
  ["/panel/importar", "fa-file-excel", "Carga masiva"],
  ["/panel/ventas", "fa-cash-register", "Ventas protegidas"],
  ["/panel/ventas-directas", "fa-handshake", "Ventas por fuera"],
  ["/panel/garage", "fa-warehouse", "Mi garage"],
  ["/panel/alertas", "fa-bell", "Mis alertas"],
  ["/panel/autos", "fa-car-side", "Mis autos en venta"],
  ["/panel/tiendas", "fa-store", "Mis tiendas"],
  ["/panel/equipo", "fa-people-group", "Mi equipo"],
  ["/panel/pedidos-tienda", "fa-clipboard-list", "Pedidos de tiendas"],
  ["/panel/trabajo", "fa-id-badge", "Donde trabajo"],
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
        <NavLink to="/notificaciones">
          <i className="fa-solid fa-inbox" aria-hidden="true" /> Notificaciones
        </NavLink>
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
