/** Componentes pequeños reutilizables. */
import { useEffect, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export function Loader({ label = "Cargando…" }) {
  return (
    <div className="loader" role="status">
      <span className="loader-gear" aria-hidden="true">
        <i className="fa-solid fa-gear fa-spin" />
      </span>
      <span>{label}</span>
    </div>
  );
}

/** Placeholder animado mientras cargan las tarjetas de piezas. */
export function SkeletonGrid({ count = 8 }) {
  return (
    <div className="part-grid" aria-busy="true" aria-label="Cargando piezas">
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="skeleton skeleton-card" />
      ))}
    </div>
  );
}

export function EmptyState({ icon = "fa-box-open", title, children, action }) {
  return (
    <div className="empty-state">
      <i className={`fa-solid ${icon}`} aria-hidden="true" />
      <h3>{title}</h3>
      {children && <p>{children}</p>}
      {action}
    </div>
  );
}

/** Campo de contraseña con botón de "ojito" para mostrar/ocultar. */
export function PasswordInput({ id, value, onChange, autoComplete = "current-password", ...rest }) {
  const [visible, setVisible] = useState(false);
  return (
    <div className="password-field">
      <input
        id={id}
        type={visible ? "text" : "password"}
        value={value}
        onChange={onChange}
        autoComplete={autoComplete}
        {...rest}
      />
      <button
        type="button"
        className="eye-btn"
        onClick={() => setVisible((v) => !v)}
        aria-label={visible ? "Ocultar contraseña" : "Mostrar contraseña"}
        aria-pressed={visible}
      >
        <i className={`fa-regular ${visible ? "fa-eye-slash" : "fa-eye"}`} aria-hidden="true" />
      </button>
    </div>
  );
}

/** Indicador de fuerza de contraseña (orientativo; la validación real es del backend). */
export function PasswordStrength({ password }) {
  if (!password) return null;
  let score = 0;
  if (password.length >= 8) score++;
  if (password.length >= 12) score++;
  if (/[A-Z]/.test(password) && /[a-z]/.test(password)) score++;
  if (/\d/.test(password)) score++;
  if (/[^A-Za-z0-9]/.test(password)) score++;
  const levels = ["Muy débil", "Débil", "Regular", "Buena", "Fuerte", "Muy fuerte"];
  return (
    <div className="strength" aria-live="polite">
      <div className="strength-bar">
        <span style={{ width: `${(score / 5) * 100}%` }} data-level={score} />
      </div>
      <small>{levels[score]}</small>
    </div>
  );
}

export function StarRating({ value = 0, onChange, size = "", count }) {
  const [hover, setHover] = useState(0);
  const shown = hover || value;
  return (
    <span className={`stars ${size}`} onMouseLeave={() => setHover(0)}>
      {[1, 2, 3, 4, 5].map((n) => {
        const full = shown >= n;
        const half = !full && shown >= n - 0.5;
        const icon = full ? "fa-solid fa-star" : half ? "fa-solid fa-star-half-stroke" : "fa-regular fa-star";
        return onChange ? (
          <button
            key={n}
            type="button"
            className="star-btn"
            onMouseEnter={() => setHover(n)}
            onClick={() => onChange(n)}
            aria-label={`${n} estrella${n > 1 ? "s" : ""}`}
          >
            <i className={icon} aria-hidden="true" />
          </button>
        ) : (
          <i key={n} className={icon} aria-hidden="true" />
        );
      })}
      {count !== undefined && <span className="stars-count">({count})</span>}
    </span>
  );
}

export function Pagination({ page, count, pageSize = 12, onChange }) {
  const pages = Math.ceil(count / pageSize);
  if (pages <= 1) return null;
  return (
    <nav className="pagination" aria-label="Paginación">
      <button className="btn btn-ghost" disabled={page <= 1} onClick={() => onChange(page - 1)}>
        <i className="fa-solid fa-chevron-left" aria-hidden="true" /> Anterior
      </button>
      <span>
        Página {page} de {pages}
      </span>
      <button className="btn btn-ghost" disabled={page >= pages} onClick={() => onChange(page + 1)}>
        Siguiente <i className="fa-solid fa-chevron-right" aria-hidden="true" />
      </button>
    </nav>
  );
}

const STATUS_COLORS = {
  // «Busco esta pieza»
  abierta: "orange",
  conseguida: "green",
  cerrada: "muted",
  vencida: "muted",
  pendiente_pago: "muted",
  pagado: "teal",
  alistando: "amber",
  lista: "orange",
  entregada: "green",
  cancelada: "red",
  activa: "green",
  pausada: "amber",
  vendida: "muted",
  abierto: "orange",
  en_revision: "amber",
  resuelto: "green",
  descartado: "muted",
};

export function StatusBadge({ status, label }) {
  return <span className={`badge badge-${STATUS_COLORS[status] || "muted"}`}>{label || status}</span>;
}

/** Definiciones únicas: las usa la insignia (tooltip) y la página /insignias. */
export const BADGE_TEXT = {
  official: "Tienda Oficial: la opera YonkeParts. YonkeParts es el vendedor y responde directamente por la venta.",
  verified: "Verificado: YonkeParts revisó la identidad del vendedor, su domicilio y que la tienda existe. No es una garantía de la pieza.",
};

export function VerifiedBadge({ official }) {
  // span con title en lugar de enlace: muchas insignias viven dentro de tarjetas que ya son enlaces
  return official ? (
    <span className="verified official" title={BADGE_TEXT.official} aria-label={BADGE_TEXT.official}>
      <i className="fa-solid fa-shield-halved" aria-hidden="true" /> Oficial
    </span>
  ) : (
    <span className="verified" title={BADGE_TEXT.verified} aria-label={BADGE_TEXT.verified}>
      <i className="fa-solid fa-circle-check" aria-hidden="true" /> Verificado
    </span>
  );
}

export function Modal({ open, onClose, title, children }) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title} onMouseDown={(e) => e.stopPropagation()}>
        <header className="modal-head">
          <h3>{title}</h3>
          <button className="icon-btn" onClick={onClose} aria-label="Cerrar">
            <i className="fa-solid fa-xmark" aria-hidden="true" />
          </button>
        </header>
        {children}
      </div>
    </div>
  );
}

/** Protege rutas: requiere sesión y, opcionalmente, rol de moderador/admin. */
export function ProtectedRoute({ children, role }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <Loader />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  if (role === "admin" && !user.is_admin) return <Navigate to="/" replace />;
  if (role === "moderator" && !user.is_moderator) return <Navigate to="/" replace />;
  return children;
}

/** Campo de formulario con etiqueta, ayuda y error. */
export function Field({ label, htmlFor, error, hint, children, optional }) {
  return (
    <div className={`field ${error ? "has-error" : ""}`}>
      {label && (
        <label htmlFor={htmlFor}>
          {label} {optional && <span className="optional">(opcional)</span>}
        </label>
      )}
      {children}
      {hint && !error && <small className="hint">{hint}</small>}
      {error && <small className="error-text">{error}</small>}
    </div>
  );
}
