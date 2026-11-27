import { useEffect, useMemo, useState } from "react";
import { Link, NavLink, useSearchParams } from "react-router-dom";
import { errorMessage, fieldErrors } from "../api/client";
import { legalApi } from "../api/services";
import { EmptyState, Field, Loader } from "../components/common";
import Markdown, { parseMarkdown } from "../components/Markdown";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { formatDate } from "../utils/format";

const LEGAL_LINKS = [
  ["/terminos", "Términos y Condiciones", "fa-file-contract"],
  ["/privacidad", "Aviso de Privacidad", "fa-user-shield"],
  ["/privacidad/derechos-arco", "Derechos ARCO", "fa-id-card"],
  ["/cookies", "Cookies y almacenamiento", "fa-cookie-bite"],
];

function LegalShell({ children, toc = [] }) {
  return (
    <div className="container legal-page">
      <aside className="legal-nav">
        <nav aria-label="Documentos legales">
          {LEGAL_LINKS.map(([to, label, icon]) => (
            <NavLink key={to} to={to} end>
              <i className={`fa-solid ${icon}`} aria-hidden="true" /> {label}
            </NavLink>
          ))}
        </nav>
        {toc.length > 0 && (
          <nav className="legal-toc" aria-label="Contenido">
            <strong>En este documento</strong>
            {toc.map((h) => (
              <a key={h.id} href={`#${h.id}`}>
                {h.text}
              </a>
            ))}
          </nav>
        )}
      </aside>
      <article className="legal-body">{children}</article>
    </div>
  );
}

/** Página de un documento legal (vigente o una versión anterior con ?version=). */
export function LegalDocumentPage({ kind }) {
  const [params, setParams] = useSearchParams();
  const version = params.get("version") || undefined;
  const [doc, setDoc] = useState(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    setDoc(null);
    legalApi.get(kind, version).then(setDoc).catch(() => setError(true));
  }, [kind, version]);

  const parsed = useMemo(() => (doc ? parseMarkdown(doc.content) : null), [doc]);

  if (error) return <EmptyState icon="fa-file-circle-xmark" title="No encontramos este documento" />;
  if (!doc) return <Loader />;
  // El primer encabezado (#) ya se muestra como título de la página
  const blocks = parsed.blocks[0]?.type === "h" && parsed.blocks[0].level === 1 ? parsed.blocks.slice(1) : parsed.blocks;

  return (
    <LegalShell toc={parsed.headings}>
      <header className="legal-head">
        <h1>{doc.title}</h1>
        <div className="legal-meta">
          <span className="badge badge-teal">Versión {doc.version}</span>
          <span className="muted">Vigente desde {formatDate(doc.effective_date)}</span>
          {doc.versions.length > 1 && (
            <select value={doc.version} onChange={(e) => setParams({ version: e.target.value })} aria-label="Ver otra versión">
              {doc.versions.map((v) => (
                <option key={v.version} value={v.version}>
                  v{v.version} {v.is_current ? "(vigente)" : ""}
                </option>
              ))}
            </select>
          )}
          <button className="btn btn-ghost btn-sm no-print" onClick={() => window.print()}>
            <i className="fa-solid fa-print" aria-hidden="true" /> Imprimir o PDF
          </button>
        </div>
        {doc.summary && (
          <div className="legal-summary">
            <i className="fa-solid fa-circle-info" aria-hidden="true" />
            <p>
              <strong>En resumen: </strong>
              {doc.summary}
            </p>
          </div>
        )}
      </header>
      <Markdown blocks={blocks} />
    </LegalShell>
  );
}

/** Formulario de solicitud de derechos ARCO. Acepta ?derecho=cancelacion para precargar. */
export function ArcoRequestPage() {
  const { user } = useAuth();
  const toast = useToast();
  const [params] = useSearchParams();
  const [form, setForm] = useState({
    full_name: user ? [user.first_name, user.last_name].filter(Boolean).join(" ") : "",
    email: user?.email || "",
    right: params.get("derecho") || "acceso",
    description: "",
  });
  const [errors, setErrors] = useState({});
  const [sent, setSent] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  const RIGHTS = [
    ["acceso", "Acceso: saber qué datos tienen de mí"],
    ["rectificacion", "Rectificación: corregir mis datos"],
    ["cancelacion", "Cancelación: eliminar mi cuenta y mis datos"],
    ["oposicion", "Oposición: que no usen mis datos para cierto fin"],
    ["revocacion", "Revocar mi consentimiento"],
  ];

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      setSent(await legalApi.arco(form));
    } catch (err) {
      setErrors(fieldErrors(err));
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <LegalShell>
      <header className="legal-head">
        <h1>Solicitud de derechos ARCO</h1>
        <p className="muted">
          Acceso, Rectificación, Cancelación u Oposición al tratamiento de tus datos personales, o revocación de tu
          consentimiento. Es gratuito. Te respondemos en un máximo de 20 días hábiles.
        </p>
      </header>
      {sent ? (
        <div className="result-card ok">
          <span className="result-icon" aria-hidden="true">
            <i className="fa-solid fa-envelope-circle-check" />
          </span>
          <h2>Recibimos tu solicitud</h2>
          <p>
            Folio <strong>{sent.folio}</strong>. Te responderemos a <strong>{sent.email}</strong> a más tardar el{" "}
            <strong>{formatDate(sent.due_date)}</strong>.
          </p>
          <p className="muted small">
            Para proteger tus datos, podemos pedirte que acredites tu identidad antes de entregar o modificar información.
          </p>
          {user && (
            <Link to="/panel/perfil#privacidad" className="btn btn-dark">
              Ver mis solicitudes
            </Link>
          )}
        </div>
      ) : (
        <form className="card stack" onSubmit={submit}>
          {form.right === "cancelacion" && (
            <div className="legal-summary warning">
              <i className="fa-solid fa-triangle-exclamation" aria-hidden="true" />
              <p>
                Al atender una cancelación eliminamos tus datos de contacto, foto y direcciones, pausamos tus
                publicaciones y cerramos tu cuenta. Los registros de pedidos se conservan sin datos de contacto el tiempo
                que exige la ley. Si quieres una copia de tus datos, descárgala antes desde Mi perfil.
              </p>
            </div>
          )}
          <Field label="Derecho que quieres ejercer" htmlFor="arco-right" error={errors.right}>
            <select id="arco-right" value={form.right} onChange={set("right")}>
              {RIGHTS.map(([v, l]) => (
                <option key={v} value={v}>
                  {l}
                </option>
              ))}
            </select>
          </Field>
          <div className="grid-2">
            <Field label="Nombre completo del titular" htmlFor="arco-name" error={errors.full_name}>
              <input id="arco-name" value={form.full_name} onChange={set("full_name")} required />
            </Field>
            <Field label="Correo para recibir la respuesta" htmlFor="arco-email" error={errors.email}>
              <input id="arco-email" type="email" value={form.email} onChange={set("email")} required />
            </Field>
          </div>
          <Field
            label="Describe tu solicitud"
            htmlFor="arco-desc"
            error={errors.description}
            hint="Indica qué datos y qué quieres que hagamos. Para rectificación, escribe el dato correcto."
          >
            <textarea id="arco-desc" rows={5} maxLength={2000} value={form.description} onChange={set("description")} required />
          </Field>
          <p className="muted small">
            {user
              ? "Como enviaste la solicitud desde tu cuenta, tu sesión sirve como primera verificación de identidad."
              : "Si no tienes cuenta o no iniciaste sesión, te pediremos por correo una identificación para verificar que eres el titular."}{" "}
            Más detalles en el <Link to="/privacidad">Aviso de Privacidad</Link>.
          </p>
          <button className="btn btn-dark" disabled={busy}>
            {busy ? "Enviando…" : "Enviar solicitud"}
          </button>
        </form>
      )}
    </LegalShell>
  );
}
