import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { orderApi } from "../api/services";
import { EmptyState, Loader, Pagination, StatusBadge } from "../components/common";
import { formatDate, formatMoney } from "../utils/format";
import DirectPurchases from "../components/DirectPurchases";

/** Lista de pedidos reutilizable (compras o ventas). */
export function OrderList({ fetcher, linkTo, emptyTitle, emptyText, showBuyer }) {
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);

  useEffect(() => {
    setData(null);
    fetcher({ status: status || undefined, page }).then(setData);
  }, [fetcher, status, page]);

  return (
    <>
      <div className="tabs" role="tablist">
        {[
          ["", "Todos"],
          ["pagado", "Pagados"],
          ["alistando", "Alistando"],
          ["lista", "Listos"],
          ["entregada", "Entregados"],
          ["cancelada", "Cancelados"],
        ].map(([value, label]) => (
          <button key={value} role="tab" aria-selected={status === value} className={status === value ? "active" : ""} onClick={() => { setStatus(value); setPage(1); }}>
            {label}
          </button>
        ))}
      </div>
      {!data ? (
        <Loader />
      ) : data.results.length === 0 ? (
        <EmptyState icon="fa-receipt" title={emptyTitle}>
          {emptyText}
        </EmptyState>
      ) : (
        <>
          <div className="order-list">
            {data.results.map((o) => (
              <Link key={o.code} to={linkTo(o)} className="order-row">
                <div className="order-thumb">
                  {o.first_item?.image ? <img src={o.first_item.image} alt="" /> : <i className="fa-solid fa-box" aria-hidden="true" />}
                </div>
                <div className="order-main">
                  <strong>{o.first_item?.title}{o.items_count > 1 && ` y ${o.items_count - 1} más`}</strong>
                  <small className="muted">
                    Folio {o.code} · {formatDate(o.created_at)} · {showBuyer ? `Comprador: ${o.buyer_username}` : o.store_name || o.seller_username}
                    {showBuyer && o.assigned_to_username && ` · Atiende: ${o.assigned_to_username}`}
                  </small>
                </div>
                <StatusBadge status={o.status} label={o.status_label} />
                <strong>{formatMoney(o.total)}</strong>
              </Link>
            ))}
          </div>
          <Pagination page={page} count={data.count} onChange={setPage} />
        </>
      )}
    </>
  );
}

export default function MyOrders() {
  return (
    <div className="container page">
      <h1>Mis compras</h1>
      <DirectPurchases />
      <OrderList
        fetcher={orderApi.purchases}
        linkTo={(o) => `/pedidos/${o.code}`}
        emptyTitle="Aún no tienes compras"
        emptyText="Cuando pagues una pieza, aquí podrás seguir su proceso y ver tu código QR."
      />
    </div>
  );
}
