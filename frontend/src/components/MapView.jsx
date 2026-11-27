/**
 * Mapa con OpenStreetMap (Leaflet).
 * points: [{ id, lat, lng, approx, title, subtitle, link, kind: "store" | "part" | "official" }]
 * - approx=true se dibuja como círculo (~1 km) para no revelar el domicilio de un particular.
 */
import { Fragment, useEffect, useMemo } from "react";
import { Circle, CircleMarker, MapContainer, Marker, Popup, TileLayer, Tooltip, useMap } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { Link } from "react-router-dom";

// Proveedor de mosaicos configurable (en producción conviene uno con API key: MapTiler, Stadia, etc.)
export const TILE_URL = import.meta.env.VITE_MAP_TILE_URL || "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png";
export const TILE_ATTRIBUTION =
  import.meta.env.VITE_MAP_ATTRIBUTION || '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>';

const ICONS = { store: "fa-store", official: "fa-shield-halved", part: "fa-gear", pin: "fa-location-dot" };

/** Pin propio con Font Awesome (evita el problema de los íconos de Leaflet con Vite). */
export function pinIcon(kind = "part", active = false) {
  return L.divIcon({
    className: "",
    html: `<span class="map-pin pin-${kind} ${active ? "active" : ""}"><i class="fa-solid ${ICONS[kind] || ICONS.pin}"></i></span>`,
    iconSize: [36, 44],
    iconAnchor: [18, 42],
    popupAnchor: [0, -38],
  });
}

function FitBounds({ points }) {
  const map = useMap();
  useEffect(() => {
    if (!points.length) return;
    if (points.length === 1) map.setView([points[0].lat, points[0].lng], points[0].approx ? 13 : 15);
    else map.fitBounds(L.latLngBounds(points.map((p) => [p.lat, p.lng])), { padding: [40, 40], maxZoom: 15 });
  }, [map, points]);
  return null;
}

export default function MapView({ points = [], height = 380, className = "" }) {
  const valid = useMemo(() => points.filter((p) => p && p.lat != null && p.lng != null), [points]);
  // Centro por defecto: Ciudad Juárez
  const center = valid[0] ? [valid[0].lat, valid[0].lng] : [31.69, -106.42];

  return (
    <div className={`map-frame ${className}`} style={{ height }}>
      <MapContainer center={center} zoom={12} scrollWheelZoom={false} style={{ height: "100%", width: "100%" }}>
        <TileLayer url={TILE_URL} attribution={TILE_ATTRIBUTION} />
        <FitBounds points={valid} />
        {valid.map((p) =>
          p.approx ? (
            <Fragment key={p.id}>
              {/* Área de ~1 km (se ve al acercar) + punto fijo visible a cualquier zoom */}
              <Circle center={[p.lat, p.lng]} radius={700} pathOptions={{ color: "#215E61", fillColor: "#215E61", fillOpacity: 0.15, weight: 1 }} />
              <CircleMarker center={[p.lat, p.lng]} radius={11} pathOptions={{ color: "#fff", weight: 3, fillColor: "#1D2128", fillOpacity: 0.85 }}>
                <HoverCard point={p} />
                <Popup>
                  <MapPopup point={p} />
                </Popup>
              </CircleMarker>
            </Fragment>
          ) : (
            <Marker key={p.id} position={[p.lat, p.lng]} icon={pinIcon(p.kind, p.active)}>
              <HoverCard point={p} />
              <Popup>
                <MapPopup point={p} />
              </Popup>
            </Marker>
          )
        )}
      </MapContainer>
      {valid.length === 0 && <div className="map-empty">Sin ubicaciones para mostrar</div>}
    </div>
  );
}

/** Vista previa al pasar el cursor (en celular aparece al tocar, junto con el detalle). */
function HoverCard({ point }) {
  return (
    <Tooltip direction="auto" offset={[0, point.approx ? -6 : -24]} opacity={1} className="map-hover">
      <div className="map-hover-card">
        {point.image ? <img src={point.image} alt="" /> : <span className="map-hover-icon"><i className="fa-solid fa-store" aria-hidden="true" /></span>}
        <span>
          <strong>{point.title}</strong>
          {point.subtitle && <small>{point.subtitle}</small>}
          {point.price && <b>{point.price}</b>}
          <em>{point.approx ? "Zona aproximada · clic para ver más" : "Clic para ver detalle"}</em>
        </span>
      </div>
    </Tooltip>
  );
}

function MapPopup({ point }) {
  return (
    <div className="map-popup">
      {point.image && <img src={point.image} alt="" />}
      <strong>{point.title}</strong>
      {point.subtitle && <span>{point.subtitle}</span>}
      {point.approx && <small>Ubicación aproximada</small>}
      {point.link && <Link to={point.link}>Ver detalle</Link>}
      <a href={`https://www.google.com/maps/dir/?api=1&destination=${point.lat},${point.lng}`} target="_blank" rel="noreferrer">
        Cómo llegar
      </a>
    </div>
  );
}
