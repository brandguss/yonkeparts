/** Tablero de pedidos de las tiendas donde trabajo (o que son mías): sin asignar, míos y todos. */
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { orderApi, storeApi, teamApi } from "../../api/services";
import { EmptyState, Loader, Pagination, StatusBadge } from "../../components/common";
import { useToast } from "../../context/ToastContext";
import { formatDate, formatMoney, timeAgo } from "../../utils/format";

const SCOPES = [
  ["unassigned", "Sin asignar", "fa-inbox"],
  ["mine", "Mis pedidos", "fa-user-tag"],
  ["", "Todos", "fa-list"],
];

export default function StoreOrders({ embedded = false }) {
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const store = params.get("store") || "";
  const scope = params.get("scope") ?? "unassigned";
  const [stores, setStores] = useState(null);
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(null);

  // Tiendas propias + tiendas donde atiendo pedidos
  useEffect(() => {
    Promise.all([storeApi.mine(), teamApi.myWork()]).then(([mine, work]) => {
      const list = [
        ...mine.filter((s) => s.is_active).map((s) => ({ slug: s.slug, name: s.name })),
        ...work.stores.filter((m) => m.can_manage_orders).map((m) => ({ slug: m.store.slug, name: m.store.name })),
      ];
      setStores(list.filter((s, i) => list.findIndex((x) => x.slug === s.slug) === i));
    });
  }, []);

  const load = () => {
    setData(null);
    orderApi.team({ store: store || undefined, scope: scope || undefined, page }).then(setData);
  };
  useEffect(load, [store, scope, page]); // eslint-disable-line react-hooks/exhaustive-deps

  const update = (key, value) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.set(key, "");
    setParams(next, { replace: true });
    setPage(1);
  };

  const take = async (order) => {
    setBusy(order.code);
    try {
      await orderApi.assign(order.code, "me");
      toast.success(`Tomaste el pedido ${order.code}.`, "take");
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  if (stores && !stores.length) {
    return (
      <EmptyState icon="fa-clipboard-list" title="No atiendes pedidos de ninguna tienda">
        Cuando una tienda te sume a su equipo con el privilegio «Atender pedidos», sus pedidos aparecerán aquí.
      </EmptyState>
    );
  }

  return (
    <div className="stack">
      <div>
        {!embedded && <h1>Pedidos de tiendas</h1>}
        <p className="muted">Toma un pedido para que el equipo sepa quién lo está alistando. El primero que lo avanza también se lo queda.</p>
      </div>

      <div className="board-filters">
        {stores && stores.length > 1 && (
          <select aria-label="Tienda" value={store} onChange={(e) => update("store", e.target.value)}>
            <option value="">Todas mis tiendas</option>
            {stores.map((s) => (
              <option key={s.slug} value={s.slug}>
                {s.name}
              </option>
            ))}
          </select>
        )}
        <div className="tabs" role="tablist">
          {SCOPES.map(([value, label, icon]) => (
            <button key={value} role="tab" aria-selected={scope === value} className={scope === value ? "active" : ""} onClick={() => update("scope", value)}>
              <i className={`fa-solid ${icon}`} aria-hidden="true" /> {label}
            </button>
          ))}
        </div>
      </div>

      {!data ? (
        <Loader />
      ) : !data.results.length ? (
        <EmptyState icon="fa-mug-hot" title={scope === "unassigned" ? "Todo está asignado" : "No hay pedidos aquí"}>
          {scope === "unassigned" ? "Cuando entre un pedido nuevo te avisaremos." : "Prueba con otra pestaña o tienda."}
        </EmptyState>
      ) : (
        <>
          <div className="order-list">
            {data.results.map((o) => (
              <div key={o.code} className="order-row board-row">
                <Link to={`/panel/ventas/${o.code}`} className="board-link">
                  <div className="order-thumb">
                    {o.first_item?.image ? <img src={o.first_item.image} alt="" /> : <i className="fa-solid fa-box" aria-hidden="true" />}
                  </div>
                  <div className="order-main">
                    <strong>
                      {o.first_item?.title}
                      {o.items_count > 1 && ` y ${o.items_count - 1} más`}
                    </strong>
                    <small className="muted">
                      {o.store_name} · Folio {o.code} · {o.paid_at ? `pagado ${timeAgo(o.paid_at)}` : formatDate(o.created_at)}
                    </small>
                    <small className={o.assigned_to_username ? "assignee-chip" : "assignee-chip none"}>
                      <i className="fa-solid fa-user-tag" aria-hidden="true" /> {o.assigned_to_username || "Sin asignar"}
                    </small>
                  </div>
                </Link>
                <StatusBadge status={o.status} label={o.status_label} />
                <strong>{formatMoney(o.total)}</strong>
                {!o.assigned_to_username && ["pagado", "alistando", "lista"].includes(o.status) && (
                  <button className="btn btn-accent btn-sm" disabled={busy === o.code} onClick={() => take(o)}>
                    Tomar
                  </button>
                )}
              </div>
            ))}
          </div>
          <Pagination page={page} count={data.count} onChange={setPage} />
        </>
      )}
    </div>
  );
}
