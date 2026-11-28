import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { catalogApi, orderApi, wantedApi } from "../../api/services";
import { useProtectedPayment } from "../../utils/config";
import { useAuth } from "../../context/AuthContext";
import InstallApp from "../../components/InstallApp";

export default function PanelHome() {
  const { user } = useAuth();
  const protectedPayment = useProtectedPayment();
  const seller = user.parts_count > 0 || user.stores_count > 0 || user.work_count > 0;
  const [stats, setStats] = useState(null);

  useEffect(() => {
    // Cada quien ve sus números: el vendedor sus piezas, lo que le piden y sus pedidos; el comprador lo suyo
    const loads = {
      wanted: wantedApi.mine().catch(() => []),
      ready: protectedPayment ? orderApi.purchases({ status: "lista", page_size: 1 }).catch(() => ({ count: 0 })) : Promise.resolve({ count: 0 }),
    };
    if (seller) {
      loads.parts = catalogApi.myParts({ status: "activa", page_size: 1 });
      loads.inbox = wantedApi.inbox({}).catch(() => ({ results: [] }));
      if (protectedPayment) loads.toPrepare = orderApi.sales({ status: "pagado", page_size: 1 }).catch(() => ({ count: 0 }));
    }
    const keys = Object.keys(loads);
    Promise.all(Object.values(loads)).then((values) => {
      const r = Object.fromEntries(keys.map((k, i) => [k, values[i]]));
      setStats({
        parts: r.parts?.count ?? 0,
        toAnswer: (r.inbox?.results || []).filter((x) => !x.my_response).length,
        toPrepare: r.toPrepare?.count ?? 0,
        myRequests: r.wanted.filter((x) => x.is_open).length,
        withAnswers: r.wanted.filter((x) => x.is_open && x.responses_count > 0).length,
        readyPurchases: r.ready.count,
      });
    });
  }, [seller, protectedPayment]);

  const tiles = !stats
    ? []
    : [
        seller && ["/panel/piezas", stats.parts, "piezas publicadas", false],
        seller && ["/panel/solicitudes", stats.toAnswer, "piezas que te piden", stats.toAnswer > 0],
        seller && protectedPayment && ["/panel/pedidos", stats.toPrepare, "pedidos por alistar", stats.toPrepare > 0],
        ["/panel/busco", stats.withAnswers, stats.withAnswers === 1 ? "búsqueda con respuestas" : "búsquedas con respuestas", stats.withAnswers > 0],
        protectedPayment && ["/mis-compras", stats.readyPurchases, "compras listas para recoger", stats.readyPurchases > 0],
      ].filter(Boolean);

  return (
    <div className="stack">
      <h1>Hola, {user.first_name || user.username}</h1>
      <InstallApp />
      {tiles.length > 0 && (
        <div className="stat-row">
          {tiles.map(([to, value, label, attention]) => (
            <Link key={label} to={to} className={`stat ${attention ? "attention" : ""}`}>
              <strong>{value}</strong>
              <span>{label}</span>
            </Link>
          ))}
        </div>
      )}
      <div className="quick-actions">
        <Link to="/panel/busco?nueva" className="quick-card">
          <i className="fa-solid fa-hand" aria-hidden="true" />
          <strong>Pedir una pieza</strong>
          <span>¿No la encuentras? Los yonkes de tu zona te dicen si la tienen.</span>
        </Link>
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
      </div>
    </div>
  );
}
