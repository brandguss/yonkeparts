import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { errorMessage } from "../api/client";
import { notifApi } from "../api/services";
import { EmptyState, Loader, Pagination } from "../components/common";
import { useToast } from "../context/ToastContext";
import { formatDate, timeAgo } from "../utils/format";
import { setSoundEnabled, soundEnabled } from "../utils/sound";

const KINDS = [
  ["", "Todas"],
  ["compra", "Compras"],
  ["venta", "Ventas"],
  ["alerta", "Alertas"],
  ["seguido", "Tiendas que sigo"],
  ["plan", "Plan"],
  ["cuenta", "Cuenta"],
];

const PREFS = [
  ["email_purchases", "Mis compras", "Confirmación y ticket, cambios de estatus, tu código QR y tu código de entrega."],
  ["email_sales", "Mis ventas", "Nuevas ventas, entregas confirmadas, cancelaciones y vencimiento de tu plan."],
  ["email_alerts", "Alertas de búsqueda", "Cuando se publica una pieza que coincide con tus alertas."],
  ["email_follows", "Tiendas y vendedores que sigo", "Cuando publican piezas nuevas."],
  ["email_monthly", "Reporte mensual", "Resumen de tus compras, ventas y ganancias del mes."],
];

/** Sonidos de la interfaz: se guardan en este dispositivo. */
function SoundPreference() {
  const [on, setOn] = useState(soundEnabled());
  return (
    <div className="card">
      <h2>Sonidos</h2>
      <label className="check privacy-toggle">
        <span className="switch">
          <input
            type="checkbox"
            checked={on}
            onChange={() => {
              setSoundEnabled(!on);
              setOn(!on);
            }}
          />
          <span aria-hidden="true" />
        </span>
        <span>
          <strong>Sonidos en la app</strong>
          <small className="muted">Al agregar al carrito, pagar, recibir una notificación, tomar o entregar un pedido. Solo en este dispositivo.</small>
        </span>
      </label>
    </div>
  );
}

function Preferences() {
  const toast = useToast();
  const [prefs, setPrefs] = useState(null);
  useEffect(() => {
    notifApi.preferences().then(setPrefs);
  }, []);
  if (!prefs) return <Loader />;

  const toggle = async (key) => {
    try {
      setPrefs(await notifApi.updatePreferences({ [key]: !prefs[key] }));
      toast.success("Preferencias guardadas.");
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  return (
    <div className="card">
      <h2>Correos que quiero recibir</h2>
      <p className="muted">Las notificaciones dentro de YonkeParts siempre aparecen en la campana. Aquí eliges cuáles llegan también a tu correo.</p>
      <ul className="pref-list">
        {PREFS.map(([key, label, hint]) => (
          <li key={key}>
            <label className="check privacy-toggle">
              <span className="switch">
                <input type="checkbox" checked={prefs[key]} onChange={() => toggle(key)} />
                <span aria-hidden="true" />
              </span>
              <span>
                <strong>{label}</strong>
                <small className="muted">{hint}</small>
              </span>
            </label>
          </li>
        ))}
      </ul>
      <p className="muted small">
        Las promociones se configuran aparte en <Link to="/panel/perfil#privacidad">Mi perfil → Privacidad y datos</Link>.
      </p>
    </div>
  );
}

export default function Notifications() {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const tab = params.get("tab") || "bandeja";
  const [kind, setKind] = useState("");
  const [unread, setUnread] = useState(false);
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);

  const load = () => notifApi.list({ kind: kind || undefined, unread: unread || undefined, page }).then(setData);
  useEffect(() => {
    if (tab === "bandeja") load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab, kind, unread, page]);

  const open = async (n) => {
    if (!n.is_read) await notifApi.read([n.id]);
    if (n.link) navigate(n.link);
    else load();
  };

  return (
    <div className="container page stack">
      <div className="page-head">
        <h1>Notificaciones</h1>
        <div className="chip-toggle">
          <button className={tab === "bandeja" ? "active" : ""} onClick={() => setParams({})}>
            <i className="fa-solid fa-inbox" aria-hidden="true" /> Bandeja
          </button>
          <button className={tab === "preferencias" ? "active" : ""} onClick={() => setParams({ tab: "preferencias" })}>
            <i className="fa-solid fa-sliders" aria-hidden="true" /> Preferencias
          </button>
        </div>
      </div>
      {tab === "preferencias" ? (
        <div className="stack">
          <SoundPreference />
          <Preferences />
        </div>
      ) : (
        <>
          <div className="toolbar">
            <div className="tabs">
              {KINDS.map(([v, l]) => (
                <button key={v} className={kind === v ? "active" : ""} onClick={() => { setKind(v); setPage(1); }}>
                  {l}
                </button>
              ))}
            </div>
            <div className="row">
              <label className="check">
                <input type="checkbox" checked={unread} onChange={(e) => { setUnread(e.target.checked); setPage(1); }} /> Solo no leídas
              </label>
              <button className="btn btn-ghost btn-sm" onClick={() => notifApi.read().then(load)}>
                Marcar todas como leídas
              </button>
            </div>
          </div>
          {!data ? (
            <Loader />
          ) : data.results.length === 0 ? (
            <EmptyState icon="fa-bell-slash" title="Sin notificaciones aquí">
              Te avisaremos de tus compras, ventas y alertas.
            </EmptyState>
          ) : (
            <>
              <div className="notif-list">
                {data.results.map((n, i) => (
                  <button key={n.id} className={`notif-row grid-item ${n.is_read ? "" : "unread"}`} style={{ "--i": Math.min(i, 11) }} onClick={() => open(n)}>
                    <span className={`bell-icon kind-${n.kind}`}>
                      <i className={`fa-solid ${n.icon}`} aria-hidden="true" />
                    </span>
                    <span className="bell-text">
                      <strong>{n.title}</strong>
                      {n.body && <small>{n.body}</small>}
                    </span>
                    <small className="muted" title={formatDate(n.created_at, true)}>
                      {n.kind_label} · {timeAgo(n.created_at)}
                    </small>
                  </button>
                ))}
              </div>
              <Pagination page={page} count={data.count} onChange={setPage} />
            </>
          )}
        </>
      )}
    </div>
  );
}
