/** Encabezado de perfil (tienda o vendedor): portada, foto, nombre, insignias, datos y acciones. */
import { formatDate } from "../utils/format";
import { StarRating, VerifiedBadge } from "./common";
import { PlanBadge } from "./social";

export default function ProfileHeader({ cover, avatar, avatarIcon = "fa-store", name, verified, official, planBadge, subtitle, rating, stats = [], since, actions }) {
  return (
    <header className="profile-header">
      <div className="profile-cover" style={cover ? { backgroundImage: `url(${cover})` } : undefined}>
        {!cover && <span className="cover-pattern" aria-hidden="true" />}
      </div>
      <div className="container profile-bar">
        <div className="profile-avatar">
          {avatar ? <img src={avatar} alt="" /> : <i className={`fa-solid ${avatarIcon}`} aria-hidden="true" />}
        </div>
        <div className="profile-main">
          <h1>
            {name}
            {(verified || official) && <VerifiedBadge official={official} />}
            <PlanBadge name={planBadge} />
          </h1>
          {subtitle && <p className="profile-sub">{subtitle}</p>}
          <div className="profile-facts">
            {rating?.count > 0 ? (
              <span className="profile-rating">
                <strong>{rating.avg}</strong> <StarRating value={rating.avg} size="sm" /> <small>({rating.count})</small>
              </span>
            ) : (
              <span className="muted">Sin calificaciones aún</span>
            )}
            {stats.map(([value, label]) => (
              <span key={label}>
                <strong>{value}</strong> {label}
              </span>
            ))}
            {since && <span className="muted">En YonkeParts desde {formatDate(since)}</span>}
          </div>
        </div>
        <div className="profile-actions">{actions}</div>
      </div>
    </header>
  );
}
