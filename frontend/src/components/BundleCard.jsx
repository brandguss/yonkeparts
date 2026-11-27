/** Tarjeta de paquete: mismo tamaño que la tarjeta de pieza, con el ahorro como dato principal. */
import { Link } from "react-router-dom";
import { formatMoney } from "../utils/format";

export default function BundleCard({ bundle }) {
  const saves = Number(bundle.savings) > 0;
  return (
    <Link to={`/paquetes/${bundle.id}`} className="part-tag bundle-card">
      <div className="part-tag-photo">
        {bundle.main_image ? (
          <img src={bundle.main_image} alt={bundle.title} loading="lazy" />
        ) : (
          <div className="photo-placeholder" aria-hidden="true">
            <i className="fa-solid fa-boxes-packing" />
          </div>
        )}
        <span className="bundle-chip">
          <i className="fa-solid fa-boxes-packing" aria-hidden="true" /> Paquete · {bundle.items.length} piezas
        </span>
        {saves && <span className="offer-ribbon">Ahorras {formatMoney(bundle.savings)}</span>}
      </div>
      <div className="part-tag-body">
        <span className="part-tag-hole" aria-hidden="true" />
        <span className="part-fitment">{bundle.items.map((i) => i.title).slice(0, 3).join(" + ")}</span>
        <h3 className="part-title">{bundle.title}</h3>
        <div className="part-price">
          <strong>{formatMoney(bundle.price)}</strong>
          {saves && <s>{formatMoney(bundle.regular_price)}</s>}
        </div>
        <div className="part-meta">
          <span>
            <i className="fa-solid fa-location-dot" aria-hidden="true" /> {bundle.location_city || "Sin ubicación"}
          </span>
          {bundle.online_payment && (
            <span className="protected-chip">
              <i className="fa-solid fa-shield-halved" aria-hidden="true" /> Pago protegido
            </span>
          )}
        </div>
        <div className="part-store">
          <i className={`fa-solid ${bundle.store ? "fa-store" : "fa-user"}`} aria-hidden="true" /> {bundle.store?.name || bundle.seller_username}
        </div>
      </div>
    </Link>
  );
}

export function BundleGrid({ bundles }) {
  return (
    <div className="part-grid">
      {bundles.map((b, i) => (
        <div key={b.id} className="grid-item" style={{ "--i": Math.min(i, 11) }}>
          <BundleCard bundle={b} />
        </div>
      ))}
    </div>
  );
}
