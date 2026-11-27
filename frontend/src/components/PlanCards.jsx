/** Tarjetas de planes para vendedores (página pública y "Mi plan"). */
import { formatMoney } from "../utils/format";

const perks = (p) => [
  "Sin comisión por venta",
  p.max_active_parts ? `Hasta ${p.max_active_parts} piezas activas` : "Piezas activas ilimitadas",
  `${p.max_stores} tienda${p.max_stores > 1 ? "s" : ""}`,
  p.monthly_boosts ? `${p.monthly_boosts} destacados al mes incluidos` : "Destacados por separado",
  `${p.max_vehicle_listings} auto${p.max_vehicle_listings > 1 ? "s" : ""} en venta a la vez`,
  `${p.max_staff} persona${p.max_staff > 1 ? "s" : ""} en tu equipo`,
  ...(p.has_badge ? [`Insignia ${p.name} en tu perfil y publicaciones`] : []),
  p.has_stats ? "Estadísticas completas de contactos" : "Total de vistas y contactos",
  ...(p.can_bulk_import ? ["Carga masiva desde Excel o CSV"] : []),
];

export default function PlanCards({ plans, currentCode, onChoose, busyCode }) {
  return (
    <div className="plan-grid">
      {plans.map((p) => {
        const current = p.code === currentCode;
        const highlighted = p.code === "pro";
        return (
          <article key={p.code} className={`plan-card ${highlighted ? "highlight" : ""} ${current ? "current" : ""}`}>
            {highlighted && <span className="plan-ribbon">El más elegido</span>}
            <h3>{p.name}</h3>
            <p className="muted">{p.tagline}</p>
            <p className="plan-price">
              {Number(p.price_monthly) === 0 ? (
                <strong>Gratis</strong>
              ) : (
                <>
                  <strong>{formatMoney(p.price_monthly)}</strong>
                  <span>/mes</span>
                </>
              )}
            </p>
            <ul className="plan-perks">
              {perks(p).map((perk) => (
                <li key={perk}>
                  <i className="fa-solid fa-check" aria-hidden="true" /> {perk}
                </li>
              ))}
            </ul>
            {onChoose &&
              (current ? (
                <span className="btn btn-ghost btn-block plan-current">Tu plan actual</span>
              ) : Number(p.price_monthly) === 0 ? (
                <span className="plan-note muted">Vuelves a este plan al cancelar o vencer el tuyo.</span>
              ) : (
                <button className={`btn btn-block ${highlighted ? "btn-accent" : "btn-dark"}`} onClick={() => onChoose(p)} disabled={busyCode === p.code}>
                  Elegir {p.name}
                </button>
              ))}
          </article>
        );
      })}
    </div>
  );
}
