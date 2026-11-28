/**
 * Vistas de anuncios: se cuentan solo cuando el anuncio aparece en pantalla (no al cargar la página).
 * Se juntan y se mandan en un solo envío; el servidor además cuenta una vez por persona cada 30 min.
 */
import { useEffect, useState } from "react";
import { adApi } from "../api/services";

const REPEAT_MS = 30 * 60 * 1000; // Igual que el servidor: no reenviar el mismo anuncio en 30 min
const sentAt = new Map();
const queue = { ads: new Set(), banners: new Set() };
let timer = null;

function flush() {
  timer = null;
  const ads = [...queue.ads];
  const banners = [...queue.banners];
  queue.ads.clear();
  queue.banners.clear();
  if (ads.length || banners.length) adApi.impressions({ ads, banners });
}

/** Registra la vista de un banner del carrusel o de un cuadro patrocinado. */
export function trackImpression(item) {
  if (!item || item.house) return; // Los mensajes propios no se miden
  const kind = item.ad_id ? "ads" : "banners";
  const id = item.ad_id || item.id;
  if (!Number.isInteger(Number(id))) return;
  const key = `${kind}:${id}`;
  const last = sentAt.get(key);
  if (last && Date.now() - last < REPEAT_MS) return;
  sentAt.set(key, Date.now());
  queue[kind].add(Number(id));
  if (!timer) timer = setTimeout(flush, 1500);
}

/** true mientras al menos `threshold` del elemento esté visible y la pestaña esté al frente. */
export function useInView(ref, threshold = 0.5) {
  const [inView, setInView] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof IntersectionObserver === "undefined") return undefined;
    let visible = false;
    const update = () => setInView(visible && document.visibilityState === "visible");
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting && entry.intersectionRatio >= threshold;
      update();
    }, { threshold: [0, threshold, 1] });
    observer.observe(el);
    document.addEventListener("visibilitychange", update);
    return () => {
      observer.disconnect();
      document.removeEventListener("visibilitychange", update);
    };
  }, [ref, threshold]);
  return inView;
}

/** Tiempo mínimo en pantalla para contar una vista (estándar de la industria: 1 segundo). */
export const VIEW_DWELL_MS = 1000;
