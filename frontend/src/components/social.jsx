/** Favoritos, WhatsApp y resumen de calificaciones. */
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { errorMessage } from "../api/client";
import { socialApi } from "../api/services";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { StarRating } from "./common";

/** Corazón para seguir una tienda ({store: slug}) o un vendedor ({seller: username}). */
export function FavoriteButton({ store, seller, initial = false, count, compact = false, onChange }) {
  const { user } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const [active, setActive] = useState(initial);
  const [total, setTotal] = useState(count);
  const [busy, setBusy] = useState(false);
  const [pop, setPop] = useState(false);

  const toggle = async () => {
    if (!user) {
      toast.info("Inicia sesión para guardar favoritos.");
      return navigate("/login", { state: { from: window.location.pathname } });
    }
    setBusy(true);
    try {
      const data = await socialApi.toggleFavorite(store ? { store } : { seller });
      setActive(data.is_favorite);
      setTotal(data.favorites_count);
      setPop(true);
      setTimeout(() => setPop(false), 400);
      toast.success(data.is_favorite ? "Agregado a tus favoritos." : "Quitado de tus favoritos.");
      onChange?.(data.is_favorite);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <button
      type="button"
      className={`btn ${compact ? "btn-sm" : ""} btn-fav ${active ? "is-active" : ""} ${pop ? "pop" : ""}`}
      onClick={toggle}
      disabled={busy}
      aria-pressed={active}
    >
      <i className={`fa-${active ? "solid" : "regular"} fa-heart`} aria-hidden="true" />
      {!compact && (active ? "En favoritos" : "Agregar a favoritos")}
      {total !== undefined && total > 0 && <span className="fav-count">{total}</span>}
    </button>
  );
}

/** Botón verde de WhatsApp. `href` ya viene armado desde la API (wa.me con mensaje). */
export function WhatsAppButton({ href, label = "WhatsApp", compact = false, block = false }) {
  if (!href) return null;
  return (
    <a href={href} target="_blank" rel="noreferrer" className={`btn btn-whatsapp ${compact ? "btn-sm" : ""} ${block ? "btn-block" : ""}`}>
      <i className="fa-brands fa-whatsapp" aria-hidden="true" /> {label}
    </a>
  );
}

/** Promedio grande + barras por número de estrellas. */
export function RatingSummary({ rating }) {
  if (!rating?.count) return <p className="muted">Todavía no tiene calificaciones.</p>;
  const max = Math.max(...Object.values(rating.distribution), 1);
  return (
    <div className="rating-summary">
      <div className="rating-big">
        <strong>{rating.avg}</strong>
        <StarRating value={rating.avg} />
        <small className="muted">{rating.count} calificación{rating.count !== 1 && "es"}</small>
      </div>
      <ul className="rating-bars">
        {[5, 4, 3, 2, 1].map((n) => (
          <li key={n}>
            <span>{n}</span>
            <i className="fa-solid fa-star" aria-hidden="true" />
            <div className="bar">
              <span style={{ width: `${(rating.distribution[n] / max) * 100}%` }} />
            </div>
            <small>{rating.distribution[n]}</small>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Insignia del plan (Pro / Yonke). */
export function PlanBadge({ name }) {
  if (!name) return null;
  return (
    <span className="plan-badge" title={`Plan ${name}: el vendedor paga un plan de YonkeParts. Indica que vende de forma constante, no que esté verificado.`}>
      <i className="fa-solid fa-bolt" aria-hidden="true" /> {name}
    </span>
  );
}
