import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { catalogApi } from "../../api/services";
import { EmptyState, Loader, Modal, Pagination, StatusBadge } from "../../components/common";
import { AvailabilityCheck, SoldOutsideModal, asSoldProduct } from "../../components/inventory";
import { useToast } from "../../context/ToastContext";
import { BoostModal } from "./MyPlan";
import { fitment, formatMoney } from "../../utils/format";

export default function MyParts() {
  const toast = useToast();
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [boosting, setBoosting] = useState(null);
  const [selling, setSelling] = useState(null); // Pieza para «Vendí por fuera»
  const [checks, setChecks] = useState([]); // Piezas que esperan «¿sigue disponible?»
  const [params, setParams] = useSearchParams();
  const [reviewing, setReviewing] = useState(null); // Abierta desde una notificación (?revisar=id)

  const load = () => {
    catalogApi.myParts({ status: status || undefined, q: q || undefined, page }).then(setData);
    catalogApi.myParts({ needs_check: 1, page_size: 20 }).then((d) => setChecks(d.results || []));
  };
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status, page]);

  // Desde la notificación «¿Ya vendiste…?» o «¿Sigue disponible…?»
  useEffect(() => {
    const id = params.get("revisar");
    if (!id) return;
    catalogApi
      .part(id)
      .then(setReviewing)
      .catch(() => {});
  }, [params]);

  const closeReview = () => {
    setReviewing(null);
    params.delete("revisar");
    setParams(params, { replace: true });
  };

  const changeStatus = async (part, newStatus) => {
    try {
      await catalogApi.setStatus(part.id, newStatus);
      toast.success("Estado actualizado.");
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  const remove = async (part) => {
    if (!window.confirm(`¿Eliminar «${part.title}»? Esta acción no se puede deshacer.`)) return;
    try {
      await catalogApi.deletePart(part.id);
      toast.success("Pieza eliminada.");
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  return (
    <div className="stack">
      <div className="page-head">
        <h1>Mis piezas</h1>
        <Link to="/panel/publicar" className="btn btn-accent">
          <i className="fa-solid fa-plus" aria-hidden="true" /> Publicar pieza
        </Link>
      </div>
      <div className="toolbar">
        <div className="tabs">
          {[["", "Todas"], ["activa", "Activas"], ["pausada", "Pausadas"], ["vendida", "Vendidas"]].map(([v, l]) => (
            <button key={v} className={status === v ? "active" : ""} onClick={() => { setStatus(v); setPage(1); }}>
              {l}
            </button>
          ))}
        </div>
        <form onSubmit={(e) => { e.preventDefault(); setPage(1); load(); }}>
          <input type="search" placeholder="Buscar en mis piezas" value={q} onChange={(e) => setQ(e.target.value)} />
        </form>
      </div>
      {checks.length > 0 && (
        <section className="card checks-card">
          <h2>
            <i className="fa-solid fa-clipboard-check" aria-hidden="true" /> Revisa {checks.length === 1 ? "esta pieza" : `estas ${checks.length} piezas`}
          </h2>
          <p className="muted small">Mantener tu catálogo al día evita que te escriban por piezas que ya vendiste.</p>
          {checks.map((p) => (
            <AvailabilityCheck key={p.id} part={p} onSold={(x) => setSelling(asSoldProduct(x))} onDone={load} />
          ))}
        </section>
      )}

      {!data ? (
        <Loader />
      ) : data.results.length === 0 ? (
        <EmptyState icon="fa-boxes-stacked" title="No tienes piezas aquí" action={<Link to="/panel/publicar" className="btn btn-dark">Publicar mi primera pieza</Link>} />
      ) : (
        <>
          <div className="table-wrap">
            <table className="table parts-table">
              <thead>
                <tr>
                  <th className="col-part">Pieza</th>
                  <th className="num col-price">Precio</th>
                  <th className="num col-small">Stock</th>
                  <th className="col-status">Estado</th>
                  <th className="num col-small">Vistas</th>
                  <th className="col-actions" aria-label="Acciones" />
                </tr>
              </thead>
              <tbody>
                {data.results.map((p) => (
                  <tr key={p.id}>
                    <td>
                      <div className="cell-part">
                        <div className="order-thumb">{p.main_image ? <img src={p.main_image} alt="" /> : <i className="fa-solid fa-box" aria-hidden="true" />}</div>
                        <div className="cell-text">
                          <Link to={`/partes/${p.id}`} className="cell-title" title={p.title}>{p.title}</Link>
                          <small className="muted cell-sub">{fitment(p)}{p.store && ` · ${p.store.name}`}</small>
                        </div>
                      </div>
                    </td>
                    <td className="num nowrap">
                      {formatMoney(p.final_price)}
                      {p.offer && <small className="badge badge-orange">-{p.offer.discount_percent}%</small>}
                    </td>
                    <td className="num">{p.stock}</td>
                    <td>
                      <div className="cell-badges">
                        <StatusBadge status={p.status} label={p.status_label} />
                        {p.moderation_paused && (
                          <small className="moderation-note" title="La pausó moderación por un reporte. Escríbenos a soporte para revisarla.">
                            <i className="fa-solid fa-flag" aria-hidden="true" /> Por moderación
                          </small>
                        )}
                        {p.is_boosted && <span className="badge badge-orange">Destacada</span>}
                      </div>
                    </td>
                    <td className="num">{p.views_count}</td>
                    <td className="row-actions">
                      {p.stock > 0 && ["activa", "pausada"].includes(p.status) && (
                        <button className="icon-btn sold-btn" onClick={() => setSelling(asSoldProduct(p))} aria-label="Vendí por fuera" title="Vendí por fuera (WhatsApp, teléfono, en el local)">
                          <i className="fa-solid fa-handshake" aria-hidden="true" />
                        </button>
                      )}
                      {p.status === "activa" && (
                        <button className={`icon-btn ${p.is_boosted ? "boosted" : ""}`} onClick={() => setBoosting(p)} aria-label={p.is_boosted ? "Extender destacado" : "Destacar"} title={p.is_boosted ? "Destacada: extender" : "Destacar"}>
                          <i className="fa-solid fa-rocket" aria-hidden="true" />
                        </button>
                      )}
                      <Link to={`/panel/piezas/${p.id}/editar`} className="icon-btn" aria-label="Editar">
                        <i className="fa-solid fa-pen" aria-hidden="true" />
                      </Link>
                      {p.status === "activa" ? (
                        <button className="icon-btn" onClick={() => changeStatus(p, "pausada")} aria-label="Pausar">
                          <i className="fa-solid fa-pause" aria-hidden="true" />
                        </button>
                      ) : (
                        <button className="icon-btn" onClick={() => changeStatus(p, "activa")} aria-label="Activar">
                          <i className="fa-solid fa-play" aria-hidden="true" />
                        </button>
                      )}
                      <button className="icon-btn danger" onClick={() => remove(p)} aria-label="Eliminar">
                        <i className="fa-regular fa-trash-can" aria-hidden="true" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted small table-legend">
            <i className="fa-solid fa-handshake" aria-hidden="true" /> <strong>Vendí por fuera</strong>: si cerraste el trato por WhatsApp,
            teléfono o en tu local, regístralo para descontar la existencia. No tiene costo.
          </p>
          <Pagination page={page} count={data.count} onChange={setPage} />
        </>
      )}
      <BoostModal part={boosting} onClose={() => setBoosting(null)} onDone={load} />
      {selling && <SoldOutsideModal product={selling} onClose={() => setSelling(null)} onDone={load} />}
      <Modal open={Boolean(reviewing)} onClose={closeReview} title="Revisa tu pieza">
        {reviewing && (
          <AvailabilityCheck
            part={{ ...reviewing, main_image: reviewing.images?.[0]?.image }}
            onSold={(x) => {
              closeReview();
              setSelling(asSoldProduct({ ...x, final_price: reviewing.final_price }));
            }}
            onDone={() => {
              closeReview();
              load();
            }}
          />
        )}
      </Modal>
    </div>
  );
}
