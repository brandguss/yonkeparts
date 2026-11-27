import { createContext, useCallback, useContext, useState } from "react";
import { playSound } from "../utils/sound";

const ToastContext = createContext(null);

/** Notificaciones breves en la esquina inferior. */
export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const push = useCallback((message, type = "info") => {
    const id = Date.now() + Math.random();
    setToasts((list) => [...list, { id, message, type }]);
    setTimeout(() => setToasts((list) => list.filter((t) => t.id !== id)), 4200);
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
  };

  const icons = { info: "fa-circle-info", success: "fa-circle-check", error: "fa-triangle-exclamation" };

  return (
    <ToastContext.Provider value={toast}>
      {children}
      <div className="toast-stack" role="status" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className={`toast toast-${t.type}`}>
            <i className={`fa-solid ${icons[t.type]}`} aria-hidden="true" />
            <span>{t.message}</span>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export const useToast = () => useContext(ToastContext);
