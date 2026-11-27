import { Link } from "react-router-dom";
import { fitment, formatMoney } from "../utils/format";
import { StarRating, VerifiedBadge } from "./common";

/**
 * Tarjeta de pieza con forma de etiqueta de inventario de yonke:
 * perforación arriba, la compatibilidad (marca/modelo/años) como dato principal.
 */
export default function PartCard({ part }) {
  const hasOffer = part.offer && Number(part.final_price) < Number(part.price);
  return (
    <Link to={`/partes/${part.id}`} className="part-tag">
      <div className="part-tag-photo">
        {part.main_image ? (
          <img src={part.main_image} alt={part.title} loading="lazy" />
        ) : (
          <div className="photo-placeholder" aria-hidden="true">
            <i className="fa-solid fa-car-battery" />
          </div>
        )}
        {hasOffer && <span className="offer-ribbon">-{part.offer.discount_percent}%</span>}
        <span className={`condition-chip cond-${part.condition}`}>{part.condition_label}</span>
      </div>
      <div className="part-tag-body">
        <span className="part-tag-hole" aria-hidden="true" />
        <p className="part-fitment">{fitment(part)}</p>
        <h3 className="part-title">{part.title}</h3>
        <div className="part-price">
          <strong>{formatMoney(part.final_price)}</strong>
          {hasOffer && <s>{formatMoney(part.price)}</s>}
        </div>
        <div className="part-meta">
          <span>
            <i className="fa-solid fa-location-dot" aria-hidden="true" /> {part.location_city || "Sin ubicación"}
          </span>
          {part.rating_count > 0 && <StarRating value={part.rating_avg} count={part.rating_count} size="sm" />}
        </div>
        {part.store && (
          <div className="part-store">
            <i className="fa-solid fa-store" aria-hidden="true" /> {part.store.name}
            {(part.store.is_verified || part.store.is_official) && <VerifiedBadge official={part.store.is_official} />}
          </div>
        )}
      </div>
    </Link>
  );
}

export function PartGrid({ parts }) {
  return (
    <div className="part-grid">
      {parts.map((p) => (
        <PartCard key={p.id} part={p} />
      ))}
    </div>
  );
}
