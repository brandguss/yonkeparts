/** Tarjetas de autos en venta (se usan en el inicio sin cargar el mapa). */
import { Link } from "react-router-dom";
import { VerifiedBadge } from "./common";
import { formatMoney, timeAgo } from "../utils/format";

export const km = (n) => (n || n === 0 ? `${new Intl.NumberFormat("es-MX").format(n)} km` : null);

export function VehicleCard({ v }) {
  return (
    <Link to={`/autos/${v.id}`} className="part-tag vehicle-card">
      <div className="part-tag-photo">
        {v.main_image ? <img src={v.main_image} alt={v.title} loading="lazy" /> : <div className="photo-placeholder" aria-hidden="true"><i className="fa-solid fa-car-side" /></div>}
        <span className={`condition-chip vcond-${v.condition}`}>{v.condition_label}</span>
      </div>
      <div className="part-tag-body">
        <span className="part-tag-hole" aria-hidden="true" />
        <h3 className="vehicle-title">{v.title}</h3>
        <p className="vehicle-specs">{[km(v.mileage_km), v.transmission_label].filter(Boolean).join(" · ")}</p>
        <div className="part-price">
          <strong>{formatMoney(v.price)}</strong>
          {v.negotiable && <small className="muted">negociable</small>}
        </div>
        <div className="part-meta">
          <span>
            <i className="fa-solid fa-location-dot" aria-hidden="true" /> {v.location_city || "Sin ubicación"}
          </span>
          <span>{timeAgo(v.created_at)}</span>
        </div>
        {v.store && (
          <div className="part-store">
            <i className="fa-solid fa-store" aria-hidden="true" /> {v.store.name}
            {(v.store.is_verified || v.store.is_official) && <VerifiedBadge official={v.store.is_official} />}
          </div>
        )}
      </div>
    </Link>
  );
}

export function VehicleGrid({ items }) {
  return (
    <div className="part-grid">
      {items.map((v, i) => (
        <div key={v.id} className="grid-item" style={{ "--i": Math.min(i, 11) }}>
          <VehicleCard v={v} />
        </div>
      ))}
    </div>
  );
}

