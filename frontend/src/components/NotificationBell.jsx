/** Campana de notificaciones con contador y lista rápida. Se actualiza cada 60 s y al cambiar de página. */
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { notifApi } from "../api/services";
import { timeAgo } from "../utils/format";
import { playSound } from "../utils/sound";

export default function NotificationBell() {
  const [data, setData] = useState({ unread_count: 0, latest: [] });
  const [open, setOpen] = useState(false);
  const [ring, setRing] = useState(false);
  const ref = useRef(null);
  const prevCount = useRef(null); // null = primera carga: no suena por avisos viejos
  const location = useLocation();
  const navigate = useNavigate();

  const load = useCallback(() => {
    notifApi
      .summary()
      .then((d) => {
        if (prevCount.current !== null && d.unread_count > prevCount.current) {
          playSound("notify");
          setRing(true);
          setTimeout(() => setRing(false), 1000);
        }
        prevCount.current = d.unread_count;
        setData(d);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    load();
    const timer = setInterval(() => document.visibilityState === "visible" && load(), 60000);
    return () => clearInterval(timer);
  }, [load]);

  useEffect(() => {
    setOpen(false);
    load();
  }, [location.pathname, load]);

  useEffect(() => {
    const close = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  const go = async (n) => {
    if (!n.is_read) await notifApi.read([n.id]).catch(() => {});
    setOpen(false);
    if (n.link) navigate(n.link);
    load();
  };

  const readAll = async () => {
    await notifApi.read();
    load();
  };

  return (
    <div className="bell" ref={ref}>
      <button
        className={`icon-btn bell-btn ${ring ? "ring" : ""}`}
        onClick={() => setOpen((o) => !o)}
        aria-label={`Notificaciones, ${data.unread_count} sin leer`}
        aria-expanded={open}
      >
        <i className="fa-solid fa-bell" aria-hidden="true" />
        {data.unread_count > 0 && <span className="cart-count" key={data.unread_count}>{data.unread_count > 99 ? "99+" : data.unread_count}</span>}
      </button>
      {open && (
        <div className="dropdown bell-panel">
          <div className="bell-head">
            <strong>Notificaciones</strong>
            {data.unread_count > 0 && (
              <button className="link-btn" onClick={readAll}>
                Marcar todas como leídas
              </button>
            )}
          </div>
          {data.latest.length === 0 ? (
            <p className="muted bell-empty">No tienes notificaciones todavía.</p>
          ) : (
            data.latest.map((n) => (
              <button key={n.id} className={`bell-item ${n.is_read ? "" : "unread"}`} onClick={() => go(n)}>
                <span className={`bell-icon kind-${n.kind}`}>
                  <i className={`fa-solid ${n.icon}`} aria-hidden="true" />
                </span>
                <span className="bell-text">
                  <strong>{n.title}</strong>
                  {n.body && <small>{n.body}</small>}
                  <small className="muted">{timeAgo(n.created_at)}</small>
                </span>
              </button>
            ))
          )}
          <Link to="/notificaciones" className="bell-all">
            Ver todas
          </Link>
        </div>
      )}
    </div>
  );
}
