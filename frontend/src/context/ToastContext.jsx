import { createContext, useCallback, useContext, useState } from "react";
import { playSound } from "../utils/sound";

const ToastContext = createContext(null);

/** Notificaciones breves en la esquina inferior. */
export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const push = useCallback((message, type = "info", extra = {}) => {
    const id = Date.now() + Math.random();
    setToasts((list) => [...list, { id, message, type, ...extra }]);
    setTimeout(() => setToasts((list) => list.filter((t) => t.id !== id)), extra.duration || 4200);
  }, []);

  // El segundo argumento cambia el sonido ("cart", "complete", "take"…) o lo quita con false
  const toast = {
    info: (m) => push(m, "info"),
    success: (m, sound = "success") => {
      if (sound) playSound(sound);
      push(m, "success");
    },
    error: (m, sound = "error") => {
      if (sound) playSound(sound);
      push(m, "error");
    },
    // Aviso de una notificación nueva (venta, pago, estatus…): título + texto, clic para abrirla
    notify: ({ title, body, onClick, sound = "notify" }) => {
      if (sound) playSound(sound);
      push(body, "notify", { title, onClick, duration: 7000 });
    },
  };

  const icons = { info: "fa-circle-info", success: "fa-circle-check", error: "fa-triangle-exclamation", notify: "fa-bell" };

  return (
    <ToastContext.Provider value={toast}>
      {children}
      <div className="toast-stack" role="status" aria-live="polite">
        {toasts.map((t) =>
          t.onClick ? (
            <button
              key={t.id}
              type="button"
              className={`toast toast-${t.type}`}
              onClick={() => {
                t.onClick();
                setToasts((list) => list.filter((x) => x.id !== t.id));
              }}
            >
              <i className={`fa-solid ${icons[t.type]}`} aria-hidden="true" />
              <span>
                {t.title && <strong>{t.title}</strong>}
                {t.message}
              </span>
            </button>
          ) : (
            <div key={t.id} className={`toast toast-${t.type}`}>
              <i className={`fa-solid ${icons[t.type]}`} aria-hidden="true" />
              <span>
                {t.title && <strong>{t.title}</strong>}
                {t.message}
              </span>
            </div>
          )
        )}
      </div>
    </ToastContext.Provider>
  );
}

export const useToast = () => useContext(ToastContext);
