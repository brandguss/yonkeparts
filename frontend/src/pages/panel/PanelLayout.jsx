import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { useProtectedPayment } from "../../utils/config";

/**
 * Menú del panel agrupado y según lo que hace cada usuario: quien solo compra no ve herramientas de vendedor,
 * y lo de tienda/equipo aparece cuando aplica. Cada enlace: [ruta, ícono, texto, coincidencia exacta].
 */
function menuFor(user, protectedPayment) {
  const seller = user.parts_count > 0 || user.stores_count > 0 || user.work_count > 0 || user.plan?.code !== "gratis";
  const business = user.stores_count > 0 || user.work_count > 0 || seller;
  const groups = [
    {
      title: "Comprar",
      links: [
        ["/mis-compras", "fa-bag-shopping", "Mis compras"],
        ["/panel/busco", "fa-magnifying-glass", "Busco una pieza"],
        ["/panel/favoritos", "fa-heart", "Favoritos"],
        ["/panel/garage", "fa-warehouse", "Mi garage"],
        ["/panel/alertas", "fa-bell", "Mis alertas"],
      ],
    },
    {
      title: "Vender",
      links: [
        ["/panel/publicar", "fa-plus", "Publicar pieza"],
        seller && ["/panel/piezas", "fa-boxes-stacked", "Mis piezas"],
        seller && ["/panel/solicitudes", "fa-hand", "Piden piezas"],
        seller && protectedPayment && ["/panel/pedidos", "fa-clipboard-list", "Pedidos"],
        seller && ["/panel/ventas-directas", "fa-handshake", "Ventas por fuera"],
        seller && ["/panel/paquetes", "fa-boxes-packing", "Mis paquetes"],
        seller && ["/panel/estadisticas", "fa-chart-column", "Estadísticas"],
        seller && user.plan?.can_bulk_import && ["/panel/importar", "fa-file-excel", "Carga masiva"],
        ["/panel/autos", "fa-car-side", "Mis autos en venta"],
      ],
    },
    business && {
      title: "Mi negocio",
      links: [
        ["/panel/tiendas", "fa-store", "Mis tiendas"],
        user.stores_count > 0 && user.plan?.max_staff > 1 && ["/panel/equipo", "fa-people-group", "Mi equipo"],
        user.work_count > 0 && ["/panel/trabajo", "fa-id-badge", "Tiendas donde trabajo"],
        ["/panel/anuncios", "fa-bullhorn", "Mis anuncios"],
        ["/panel/plan", "fa-bolt", "Mi plan y facturas"],
      ],
    },
    {
      title: "Cuenta",
      links: [
        ["/panel", "fa-gauge", "Resumen", true],
        ["/notificaciones", "fa-inbox", "Notificaciones"],
        ["/panel/perfil", "fa-user-gear", "Mi perfil"],
        ["/panel/direcciones", "fa-location-dot", "Direcciones"],
        !business && ["/panel/plan", "fa-bolt", "Planes para vender"],
      ],
    },
  ];
  return groups.filter(Boolean).map((g) => ({ ...g, links: g.links.filter(Boolean) }));
}

export default function PanelLayout() {
  const { user } = useAuth();
  const protectedPayment = useProtectedPayment();
  return (
    <div className="container dashboard">
      <aside className="side-nav" aria-label="Mi panel">
        <p className="side-nav-user">
          <strong>{user.first_name || user.username}</strong>
          <small>@{user.username}</small>
        </p>
        {menuFor(user, protectedPayment).map((group) => (
          <div key={group.title} className="side-nav-group">
            <h2>{group.title}</h2>
            {group.links.map(([to, icon, label, end]) => (
              <NavLink key={to + label} to={to} end={end}>
                <i className={`fa-solid ${icon}`} aria-hidden="true" /> {label}
              </NavLink>
            ))}
          </div>
        ))}
      </aside>
      <section className="dashboard-content">
        <Outlet />
      </section>
    </div>
  );
}
