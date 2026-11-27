/**
 * Aviso obligatorio cuando el usuario no ha aceptado la versión vigente de los Términos o del Aviso de Privacidad
 * (cuentas nuevas con Google o cuando se publica una versión nueva). No se puede cerrar sin aceptar o salir.
 */
import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { errorMessage } from "../api/client";
import { legalApi } from "../api/services";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { formatDate } from "../utils/format";

const LEGAL_PATHS = ["/terminos", "/privacidad", "/cookies"];

export default function LegalGate() {
  const { user, setUser, logout } = useAuth();
  const toast = useToast();
  const { pathname } = useLocation();
  const [checked, setChecked] = useState(false);
  const [busy, setBusy] = useState(false);
  const pending = user?.pending_legal || [];

  useEffect(() => setChecked(false), [user?.id]);

  // Se oculta mientras el usuario lee los documentos para poder revisarlos completos
  if (!pending.length || LEGAL_PATHS.some((p) => pathname.startsWith(p))) return null;

  const accept = async () => {
    setBusy(true);
    try {
      await legalApi.accept();
      setUser({ ...user, pending_legal: [] });
      toast.success("Gracias. Registramos tu aceptación.");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const isUpdate = pending.some((d) => d.version !== "1.0");
  const paths = { terminos: "/terminos", privacidad: "/privacidad" };

  return (
    <div className="modal-backdrop legal-gate">
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="legal-gate-title">
        <h2 id="legal-gate-title">{isUpdate ? "Actualizamos nuestros documentos legales" : "Antes de continuar"}</h2>
        <p className="muted">
          {isUpdate
            ? "Para seguir comprando y vendiendo en YonkeParts necesitamos que revises y aceptes la nueva versión."
            : "Para usar tu cuenta necesitamos que aceptes los siguientes documentos."}
        </p>
        <ul className="gate-docs">
          {pending.map((d) => (
            <li key={d.id}>
              <i className="fa-solid fa-file-contract" aria-hidden="true" />
              <div>
                <Link to={paths[d.kind]} target="_blank" rel="noreferrer">
                  {d.title} (v{d.version})
                </Link>
                <small className="muted">Vigente desde {formatDate(d.effective_date)}</small>
                {d.summary && <p>{d.summary}</p>}
              </div>
            </li>
          ))}
        </ul>
        <label className="check consent-check">
          <input type="checkbox" checked={checked} onChange={(e) => setChecked(e.target.checked)} />
          <span>He leído y acepto los documentos anteriores, incluido el tratamiento de mis datos patrimoniales y financieros para procesar compras y pagos.</span>
        </label>
        <div className="row-end">
          <button className="btn btn-ghost" onClick={logout}>
            Salir
          </button>
          <button className="btn btn-accent" disabled={!checked || busy} onClick={accept}>
            {busy ? "Guardando…" : "Aceptar y continuar"}
          </button>
        </div>
      </div>
    </div>
  );
}

/** Aviso informativo de almacenamiento local (no usamos cookies de rastreo, por eso no se pide consentimiento). */
export function StorageNotice() {
  const [visible, setVisible] = useState(() => {
    try {
      return !localStorage.getItem("yp_storage_notice");
    } catch {
      return false;
    }
  });
  if (!visible) return null;
  const close = () => {
    try {
      localStorage.setItem("yp_storage_notice", "1");
    } catch {
      /* navegador sin almacenamiento */
    }
    setVisible(false);
  };
  return (
    <div className="storage-notice" role="region" aria-label="Aviso de almacenamiento">
      <i className="fa-solid fa-cookie-bite" aria-hidden="true" />
      <p>
        YonkeParts no usa cookies de publicidad ni de rastreo. Solo guardamos en tu navegador lo necesario para mantener tu
        sesión. <Link to="/cookies">Más información</Link>
      </p>
      <button className="btn btn-dark btn-sm" onClick={close}>
        Entendido
      </button>
    </div>
  );
}
