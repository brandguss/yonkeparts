import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { ROLE_LABELS } from "../../utils/format";

export default function AdminLayout() {
  const { user } = useAuth();
  const links = [
    ["/admin", "fa-chart-simple", "Resumen", true],
    ["/admin/reportes", "fa-flag", "Reportes"],
    ["/admin/calificaciones", "fa-star", "Calificaciones"],
    ["/admin/usuarios", "fa-users-gear", "Usuarios y roles"],
    ["/admin/tiendas", "fa-store", "Tiendas"],
    ...(user.is_admin
      ? [
          ["/admin/ingresos", "fa-sack-dollar", "Ingresos"],
          ["/admin/privacidad", "fa-user-shield", "Solicitudes ARCO"],
          ["/admin/anuncios", "fa-rectangle-ad", "Anuncios de vendedores"],
          ["/admin/publicidad", "fa-bullhorn", "Banners del home"],
          ["/admin/ofertas", "fa-tags", "Ofertas y destacados"],
        ]
      : []),
  ];
  return (
    <div className="container dashboard admin">
      <aside className="side-nav" aria-label="Administración">
        <p className="side-nav-user">
          <strong>Administración</strong>
          <small>{ROLE_LABELS[user.role]}</small>
        </p>
        {links.map(([to, icon, label, end]) => (
          <NavLink key={to} to={to} end={end}>
            <i className={`fa-solid ${icon}`} aria-hidden="true" /> {label}
          </NavLink>
        ))}
        {user.is_admin && (
          <a href="/django-admin/" target="_blank" rel="noreferrer" className="muted-link">
            <i className="fa-solid fa-database" aria-hidden="true" /> Admin de Django
          </a>
        )}
      </aside>
      <section className="dashboard-content">
        <Outlet />
      </section>
    </div>
  );
}
