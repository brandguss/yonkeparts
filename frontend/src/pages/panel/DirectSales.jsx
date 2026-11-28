/** Ventas por fuera: el historial de lo que registraste con «Vendí por fuera», con opción de deshacer. */
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { directSaleApi } from "../../api/services";
import { EmptyState, Loader, Pagination } from "../../components/common";
import { useToast } from "../../context/ToastContext";
import { formatDate, formatMoney } from "../../utils/format";

const BUYER_CHIP = {
  sin_comprador: ["", "fa-minus"],
  pendiente: ["pending", "fa-hourglass-half"],
  confirmada: ["ok", "fa-circle-check"],
  rechazada: ["bad", "fa-circle-xmark"],
};

export default function DirectSales() {
  const toast = useToast();
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(null);

  const load = () => directSaleApi.list({ page }).then(setData);
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page]);

  const undo = async (sale) => {
    if (!window.confirm(`¿Deshacer la venta de «${sale.title}»? La existencia regresa a tu inventario.`)) return;
    setBusy(sale.id);
    try {
      await directSaleApi.undo(sale.id);
      toast.success("Venta deshecha. La existencia regresó.");
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const active = data?.results.filter((s) => !s.undone_at) || [];
  const total = active.reduce((sum, s) => sum + Number(s.total || 0), 0);

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Ventas por fuera</h1>
          <p className="muted">
            Lo que vendiste por WhatsApp, teléfono o en tu local. Se registra desde <Link to="/panel/piezas" className="link">Mis piezas</Link> con el
            botón <i className="fa-solid fa-handshake" aria-hidden="true" />. No tiene costo.
          </p>
        </div>
      </div>

      {!data ? (
        <Loader />
      ) : data.results.length === 0 ? (
        <EmptyState icon="fa-handshake" title="Aún no registras ventas por fuera" action={<Link to="/panel/piezas" className="btn btn-dark">Ir a Mis piezas</Link>}>
          Cuando cierres un trato fuera de la app, toca «Vendí por fuera» en la pieza y se descuenta de tu existencia.
        </EmptyState>
      ) : (
        <>
          <p className="muted small">
            En esta página: {active.length} venta(s) por {formatMoney(total)}.
          </p>
          <div className="table-wrap">
            <table className="table parts-table">
              <thead>
                <tr>
                  <th className="col-part">Venta</th>
                  <th className="num col-price">Total</th>
                  <th className="col-buyer">Comprador</th>
                  <th className="col-price">Fecha</th>
                  <th className="col-small" aria-label="Acciones" />
                </tr>
              </thead>
              <tbody>
                {data.results.map((s) => {
                  const [cls, icon] = BUYER_CHIP[s.buyer_status];
                  return (
                    <tr key={s.id} className={s.undone_at ? "row-muted" : ""}>
                      <td>
                        <div className="cell-part">
                          <div className="order-thumb">{s.image ? <img src={s.image} alt="" /> : <i className="fa-solid fa-box" aria-hidden="true" />}</div>
                          <div className="cell-text">
                            <span className="cell-title">
                              {s.quantity} × {s.title}
                            </span>
                            <small className="muted cell-sub">
                              {s.store_name || "A tu nombre"}
                              {s.created_by_username && s.created_by_username !== s.seller_username && ` · registró @${s.created_by_username}`}
                              {s.note && ` · ${s.note}`}
                            </small>
                          </div>
                        </div>
                      </td>
                      <td className="num">{formatMoney(s.total)}</td>
                      <td>
                        {s.undone_at ? (
                          <span className="buyer-chip">Deshecha</span>
                        ) : (
                          <span className={`buyer-chip ${cls}`} title={s.buyer_status_label}>
                            <i className={`fa-solid ${icon}`} aria-hidden="true" /> {s.buyer_username ? `@${s.buyer_username}` : "Sin indicar"}
                          </span>
                        )}
                      </td>
                      <td className="muted">{formatDate(s.created_at)}</td>
                      <td className="row-actions">
                        {s.can_undo && (
                          <button className="icon-btn" disabled={busy === s.id} onClick={() => undo(s)} aria-label="Deshacer" title="Deshacer (primeras 48 horas)">
                            <i className="fa-solid fa-rotate-left" aria-hidden="true" />
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <Pagination page={page} count={data.count} onChange={setPage} />
        </>
      )}
    </div>
  );
}
