/** Aviso para instalar YonkeParts en el celular (se oculta si ya está instalada o si el usuario lo cierra). */
import { useState } from "react";
import { useInstallApp } from "../utils/pwa";

const DISMISS_KEY = "yp_install_dismissed";

export default function InstallApp() {
  const { canInstall, ios, install } = useInstallApp();
  const [hidden, setHidden] = useState(() => {
    try {
      return localStorage.getItem(DISMISS_KEY) === "1";
    } catch {
      return false;
    }
  });
  if (hidden || (!canInstall && !ios)) return null;
  const dismiss = () => {
    try {
      localStorage.setItem(DISMISS_KEY, "1");
    } catch {
      /* almacenamiento bloqueado: solo se oculta en esta visita */
    }
    setHidden(true);
  };
  return (
    <div className="install-app" role="note">
      <img src="/icon-192.png" alt="" width="44" height="44" />
      <div>
        <strong>Instala YonkeParts en tu celular</strong>
        <p>
          {ios
            ? "En Safari toca Compartir y luego «Agregar a inicio». Publica y responde desde el patio con la cámara."
            : "Ábrela desde tu pantalla de inicio y publica con la cámara directo desde el patio."}
        </p>
      </div>
      {canInstall && (
        <button type="button" className="btn btn-accent btn-sm" onClick={() => install().then((ok) => ok && setHidden(true))}>
          Instalar
        </button>
      )}
      <button type="button" className="install-close" onClick={dismiss} aria-label="Cerrar aviso">
        <i className="fa-solid fa-xmark" aria-hidden="true" />
      </button>
    </div>
  );
}
