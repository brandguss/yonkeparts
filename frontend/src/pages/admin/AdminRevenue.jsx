import { useEffect, useState } from "react";
import { panelApi } from "../../api/services";
import { Loader } from "../../components/common";
import { formatDate, formatMoney } from "../../utils/format";

/** Ingresos de la plataforma: comisiones, suscripciones y destacados. */
export default function AdminRevenue() {
  const [days, setDays] = useState(30);
  const [data, setData] = useState(null);

  useEffect(() => {
    setData(null);
    panelApi.revenue(days).then(setData);
  }, [days]);

  if (!data) return <Loader />;
  const total = Number(data.commissions) + Number(data.protected_fees || 0) + Number(data.subscriptions) + Number(data.boosts);

  return (
    <div className="stack">
      <div className="page-head">
        <h1>Ingresos</h1>
        <select value={days} onChange={(e) => setDays(Number(e.target.value))} aria-label="Periodo">
          <option value={7}>Últimos 7 días</option>
          <option value={30}>Últimos 30 días</option>
          <option value={90}>Últimos 90 días</option>
          <option value={365}>Último año</option>
        </select>
      </div>
      <div className="stat-row">
        <div className="stat attention">
          <strong>{formatMoney(total)}</strong>
          <span>ingreso total de la plataforma</span>
        </div>
        <div className="stat">
          <strong>{formatMoney(data.protected_fees || 0)}</strong>
          <span>tarifas de Pago protegido</span>
        </div>
        <div className="stat">
          <strong>{formatMoney(data.subscriptions)}</strong>
          <span>planes de vendedores</span>
        </div>
        <div className="stat">
          <strong>{formatMoney(data.boosts)}</strong>
          <span>destacados</span>
        </div>
        <div className="stat">
          <strong>{formatMoney(data.gmv)}</strong>
          <span>ventas totales (GMV)</span>
        </div>
        <div className="stat">
          <strong>{formatMoney(data.mrr)}</strong>
          <span>ingreso mensual recurrente</span>
        </div>
      </div>
      <div className="card">
        <h2>Suscripciones activas</h2>
        {data.active_subscriptions.length ? (
          <div className="row">
            {data.active_subscriptions.map((s) => (
              <span key={s.plan__name} className="badge badge-teal">
                {s.plan__name}: {s.total}
              </span>
            ))}
          </div>
        ) : (
          <p className="muted">Nadie tiene plan de pago todavía.</p>
        )}
      </div>
      <div className="card">
        <h2>Últimos cobros</h2>
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Fecha</th>
                <th>Usuario</th>
                <th>Concepto</th>
                <th>Monto</th>
              </tr>
            </thead>
            <tbody>
              {data.recent_charges.map((c) => (
                <tr key={c.id}>
                  <td>{formatDate(c.created_at, true)}</td>
                  <td>{c.username}</td>
                  <td>{c.description}</td>
                  <td>{formatMoney(c.amount)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
