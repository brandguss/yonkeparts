import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { panelApi } from "../../api/services";
import { EmptyState, Loader, Pagination, StarRating } from "../../components/common";
import { useToast } from "../../context/ToastContext";
import { timeAgo } from "../../utils/format";

export default function AdminReviews() {
  const toast = useToast();
  const [data, setData] = useState(null);
  const [visible, setVisible] = useState("");
  const [rating, setRating] = useState("");
  const [page, setPage] = useState(1);

  const load = () => panelApi.reviews({ is_visible: visible || undefined, rating: rating || undefined, page }).then(setData);
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [visible, rating, page]);

  const toggle = async (r) => {
    try {
      await panelApi.updateReview(r.id, { is_visible: !r.is_visible });
      toast.success(r.is_visible ? "Calificación oculta." : "Calificación visible de nuevo.");
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  const remove = async (r) => {
    if (!window.confirm("¿Eliminar esta calificación definitivamente?")) return;
    await panelApi.deleteReview(r.id);
    load();
  };

  return (
    <div className="stack">
      <h1>Calificaciones</h1>
      <div className="toolbar">
        <select value={visible} onChange={(e) => { setVisible(e.target.value); setPage(1); }} aria-label="Visibilidad">
          <option value="">Todas</option>
          <option value="true">Visibles</option>
          <option value="false">Ocultas</option>
        </select>
        <select value={rating} onChange={(e) => { setRating(e.target.value); setPage(1); }} aria-label="Estrellas">
          <option value="">Cualquier calificación</option>
          {[1, 2, 3, 4, 5].map((n) => (
            <option key={n} value={n}>{n} estrella{n > 1 && "s"}</option>
          ))}
        </select>
      </div>
      {!data ? (
        <Loader />
      ) : data.results.length === 0 ? (
        <EmptyState icon="fa-star" title="Sin calificaciones con estos filtros" />
      ) : (
        <>
          <ul className="review-list admin">
            {data.results.map((r) => (
              <li key={r.id} className={r.is_visible ? "" : "row-muted"}>
                <div className="review-head">
                  <strong>{r.author_username}</strong>
                  <StarRating value={r.rating} size="sm" />
                  <Link to={`/partes/${r.part}`}>{r.part_title}</Link>
                  <small className="muted">{timeAgo(r.created_at)}</small>
                </div>
                {r.comment && <p>{r.comment}</p>}
                <div className="row">
                  <button className="btn btn-ghost btn-sm" onClick={() => toggle(r)}>
                    {r.is_visible ? "Ocultar" : "Mostrar"}
                  </button>
                  <button className="btn btn-ghost btn-sm danger" onClick={() => remove(r)}>Eliminar</button>
                </div>
              </li>
            ))}
          </ul>
          <Pagination page={page} count={data.count} onChange={setPage} />
        </>
      )}
    </div>
  );
}
