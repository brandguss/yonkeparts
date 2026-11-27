import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { panelApi } from "../../api/services";
import { Loader, StatusBadge } from "../../components/common";
import { useAuth } from "../../context/AuthContext";
import { formatDate, formatMoney } from "../../utils/format";

export default function AdminOverview() {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [orders, setOrders] = useState([]);

  useEffect(() => {
    panelApi.stats().then(setStats);
    if (user.is_admin) panelApi.orders({ page_size: 8 }).then((d) => setOrders(d.results));
  }, [user.is_admin]);

  if (!stats) return <Loader />;

  const cards = [
    ["Reportes abiertos", stats.reports_open, "/admin/reportes", stats.reports_open > 0],
    ["Usuarios", stats.users, "/admin/usuarios"],
    ["Tiendas activas", stats.stores, "/admin/tiendas"],
    ["Piezas activas", stats.parts_active, "/buscar"],
    ["Autos en venta", stats.vehicles_active, "/autos"],
    ["Pedidos en proceso", stats.orders_in_progress],
    ["Ventas cobradas", formatMoney(stats.revenue)],
  ];

  return (
    <div className="stack">
      <h1>Resumen</h1>
      <div className="stat-row">
        {cards.map(([label, value, to, attention]) => {
          const content = (
            <>
              <strong>{value}</strong>
              <span>{label}</span>
            </>
          );
          return to ? (
            <Link key={label} to={to} className={`stat ${attention ? "attention" : ""}`}>
              {content}
            </Link>
          ) : (
            <div key={label} className="stat">
              {content}
            </div>
          );
        })}
      </div>
      {user.is_admin && orders.length > 0 && (
        <div className="card">
          <h2>Pedidos recientes</h2>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Folio</th>
                  <th>Comprador</th>
                  <th>Vendedor</th>
                  <th>Total</th>
                  <th>Estado</th>
                  <th>Fecha</th>
                </tr>
              </thead>
              <tbody>
                {orders.map((o) => (
                  <tr key={o.code}>
                    <td>
                      <Link to={`/pedidos/${o.code}`}>{o.code}</Link>
                    </td>
                    <td>{o.buyer_username}</td>
                    <td>{o.store_name || o.seller_username}</td>
                    <td>{formatMoney(o.total)}</td>
                    <td>
                      <StatusBadge status={o.status} label={o.status_label} />
                    </td>
                    <td>{formatDate(o.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
