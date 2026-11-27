import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { catalogApi, orderApi } from "../../api/services";
import { useAuth } from "../../context/AuthContext";

export default function PanelHome() {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);

  useEffect(() => {
    Promise.all([
      catalogApi.myParts({ status: "activa", page_size: 1 }),
      orderApi.sales({ status: "pagado", page_size: 1 }),
      orderApi.sales({ status: "alistando", page_size: 1 }),
      orderApi.purchases({ status: "lista", page_size: 1 }),
    ]).then(([parts, paid, preparing, ready]) =>
      setStats({ parts: parts.count, toPrepare: paid.count, preparing: preparing.count, readyPurchases: ready.count })
    );
  }, []);

  return (
    <div className="stack">
      <h1>Hola, {user.first_name || user.username}</h1>
      {stats && (
        <div className="stat-row">
          <Link to="/panel/piezas" className="stat">
            <strong>{stats.parts}</strong>
            <span>piezas publicadas</span>
          </Link>
          <Link to="/panel/ventas" className={`stat ${stats.toPrepare ? "attention" : ""}`}>
            <strong>{stats.toPrepare}</strong>
            <span>ventas por alistar</span>
          </Link>
          <Link to="/panel/ventas" className="stat">
            <strong>{stats.preparing}</strong>
            <span>alistándose</span>
          </Link>
          <Link to="/mis-compras" className={`stat ${stats.readyPurchases ? "attention" : ""}`}>
            <strong>{stats.readyPurchases}</strong>
            <span>compras listas para recoger</span>
          </Link>
        </div>
      )}
      <div className="quick-actions">
        <Link to="/panel/publicar" className="quick-card">
          <i className="fa-solid fa-camera" aria-hidden="true" />
          <strong>Publicar una pieza</strong>
          <span>Toma fotos, elige el auto y ponle precio.</span>
        </Link>
        <Link to="/panel/tiendas" className="quick-card">
          <i className="fa-solid fa-store" aria-hidden="true" />
          <strong>{user.stores_count ? "Administrar mis tiendas" : "Abrir mi tienda"}</strong>
          <span>Agrupa tus piezas con tu marca y tu dirección.</span>
        </Link>
        <Link to="/panel/direcciones" className="quick-card">
          <i className="fa-solid fa-map-location-dot" aria-hidden="true" />
          <strong>Mis direcciones</strong>
          <span>Guárdalas una vez y elígelas al publicar.</span>
        </Link>
      </div>
    </div>
  );
}
