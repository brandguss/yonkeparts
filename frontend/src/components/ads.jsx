/** Piezas compartidas de la publicidad: lineamientos, vista previa y tarjeta de cuadro patrocinado. */
import { Link } from "react-router-dom";
import { adApi } from "../api/services";
import { formatDate, formatMoney } from "../utils/format";

export const AD_GUIDELINES = [
  ["fa-image", "Imagen", "Banner: 1600 × 600 px o más. Cuadro: 800 × 800 px o más. JPG, PNG o WebP de máximo 3 MB. Deja libre el lado izquierdo del banner: ahí va el texto."],
  ["fa-scale-balanced", "Veraz", "Solo piezas que sí tienes y precios reales. Si anuncias un descuento, la oferta debe existir en tus publicaciones."],
  ["fa-phone-slash", "Sin datos de contacto en la imagen", "Para eso está el botón: lleva a tu tienda, pieza o paquete y cuenta los clics."],
  ["fa-ban", "Contenido permitido", "Nada sexual, violento, discriminatorio ni ilegal. Sin logos de marcas que sugieran que eres distribuidor oficial si no lo eres. Sin mencionar a la competencia."],
  ["fa-rotate-left", "Reembolsos", "Si lo rechazamos y no lo corriges antes de que empiece tu semana, o no alcanzamos a revisarlo, te devolvemos todo. Una vez publicado, si se retira por romper estas reglas, no hay reembolso."],
  ["fa-tag", "Se identifica como anuncio", "Todos los anuncios pagados llevan la etiqueta «Anuncio» y el nombre de tu tienda."],
];

export function Guidelines({ compact }) {
  return (
    <ul className={`ad-guidelines ${compact ? "compact" : ""}`}>
      {AD_GUIDELINES.map(([icon, title, text]) => (
        <li key={title}>
          <i className={`fa-solid ${icon}`} aria-hidden="true" />
          <span>
            <strong>{title}.</strong> {text}
          </span>
        </li>
      ))}
    </ul>
  );
}

/** Cuadro patrocinado del inicio (también se usa como vista previa). */
export function SponsoredCard({ ad, preview }) {
  const body = (
    <>
      <div className="sponsored-img" style={ad.image ? { backgroundImage: `url(${ad.image})` } : undefined}>
        {!ad.image && <i className="fa-regular fa-image" aria-hidden="true" />}
        <span className="sponsored-label">Anuncio</span>
      </div>
      <div className="sponsored-body">
        <small>{ad.advertiser}</small>
        <strong>{ad.title || "Título de tu anuncio"}</strong>
        {ad.subtitle && <span>{ad.subtitle}</span>}
        <span className="sponsored-cta">
          {ad.cta_text || "Ver más"} <i className="fa-solid fa-chevron-right" aria-hidden="true" />
        </span>
      </div>
    </>
  );
  if (preview) return <div className="sponsored-card">{body}</div>;
  return (
    <Link to={ad.link_url} className="sponsored-card" onClick={() => adApi.click(ad.ad_id)}>
      {body}
    </Link>
  );
}

/** Vista previa del banner con el mismo estilo que el carrusel del inicio. */
export function BannerPreview({ ad, mobile }) {
  return (
    <div className={`banner-preview ${mobile ? "mobile" : ""}`}>
      <div className={`ad-slide ${ad.image ? "has-image" : "no-image"}`} style={ad.image ? { "--ad-img": `url(${ad.image})` } : undefined}>
        <div className="ad-text">
          <span className="ad-label">Anuncio · {ad.advertiser}</span>
          <h2 className="ad-title">{ad.title || "Título de tu anuncio"}</h2>
          {ad.subtitle && <p className="ad-sub">{ad.subtitle}</p>}
          <span className="btn btn-accent ad-cta">
            {ad.cta_text || "Ver más"} <i className="fa-solid fa-chevron-right" aria-hidden="true" />
          </span>
        </div>
      </div>
    </div>
  );
}

/**
 * Precio por tráfico de la ciudad: nivel actual, avance hacia el siguiente y aviso si va a subir.
 * Lo que se paga hoy queda fijo para todas las semanas compradas.
 */
export function TrafficPriceNote({ pricing, formatCode, noticeDays = 7 }) {
  const now = pricing.prices[formatCode];
  const full = pricing.full_prices[formatCode];
  const { next, pending } = pricing;
  const progress = next ? Math.min(100, Math.round((pricing.weekly_visitors * 100) / next.at_visitors)) : 100;

  if (pending) {
    return (
      <div className="tier-note rising" role="status">
        <i className="fa-solid fa-arrow-trend-up" aria-hidden="true" />
        <div>
          <strong>El precio sube el {formatDate(pending.from)}: {formatMoney(now)} → {formatMoney(pending.prices[formatCode])} por semana.</strong>
          <p>Esta ciudad ya tiene {pricing.weekly_visitors.toLocaleString("es-MX")} visitas por semana. Si apartas antes, conservas {formatMoney(now)} en todas tus semanas.</p>
        </div>
      </div>
    );
  }
  if (pricing.is_full_price) {
    return (
      <div className="tier-note full">
        <i className="fa-solid fa-chart-line" aria-hidden="true" />
        <div>
          <strong>{pricing.tier_label}</strong>
          <p>El inicio de esta ciudad recibe {pricing.weekly_visitors.toLocaleString("es-MX")} visitas por semana.</p>
        </div>
      </div>
    );
  }
  return (
    <div className="tier-note">
      <span className="tier-chip">{pricing.tier_label}</span>
      <p>
        Mientras la ciudad crece pagas {formatMoney(now)} en lugar de {formatMoney(full)}.
        {next && !pricing.locked && (
          <> Sube a {formatMoney(next.prices[formatCode])} cuando el inicio pase de {next.at_visitors.toLocaleString("es-MX")} visitas por semana; te avisamos {noticeDays} días antes.</>
        )}
      </p>
      {next && !pricing.locked && (
        <div className="tier-progress" aria-label={`${pricing.weekly_visitors} de ${next.at_visitors} visitas por semana`}>
          <span style={{ width: `${progress}%` }} />
        </div>
      )}
      {next && !pricing.locked && (
        <small className="muted">
          {pricing.traffic_days
            ? `Hoy: ${pricing.weekly_visitors.toLocaleString("es-MX")} visitas por semana.`
            : "Apenas empezamos a medir las visitas de esta ciudad."}{" "}
          Lo que pagas queda fijo en todas las semanas que apartes.
        </small>
      )}
    </div>
  );
}
