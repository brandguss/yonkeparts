import { useEffect, useState } from "react";
import { MapContainer, Marker, TileLayer, useMap, useMapEvents } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { errorMessage, fieldErrors } from "../api/client";
import { addressApi } from "../api/services";
import { useToast } from "../context/ToastContext";
import useMeta from "../utils/useMeta";
import { Field } from "./common";
import { TILE_ATTRIBUTION, TILE_URL, pinIcon } from "./MapView";

const EMPTY = {
  label: "",
  state: "",
  city: "",
  neighborhood: "",
  street: "",
  postal_code: "",
  references: "",
  latitude: null,
  longitude: null,
};

// ---------------------------------------------------------------------------
// Geocodificación con Nominatim (OpenStreetMap). Política de uso: máx. 1 consulta por segundo.
// ---------------------------------------------------------------------------
const NOMINATIM = "https://nominatim.openstreetmap.org";
const strip = (s) => (s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();

async function nominatim(path, params) {
  const qs = new URLSearchParams({ format: "jsonv2", addressdetails: "1", "accept-language": "es", ...params });
  const res = await fetch(`${NOMINATIM}/${path}?${qs}`, { headers: { Accept: "application/json" } });
  if (!res.ok) throw new Error("mapa");
  return res.json();
}

/** Convierte el nombre de estado de OpenStreetMap al de nuestra lista ("Coahuila de Zaragoza" → "Coahuila"). */
function matchState(osmState, states = []) {
  const target = strip(osmState).replace(/^estado de /, "");
  if (!target) return "";
  if (target === "mexico") return states.find((s) => strip(s) === "estado de mexico") || "";
  const exact = states.find((s) => strip(s).replace(/^estado de /, "") === target);
  if (exact) return exact;
  // El nombre más largo que coincida al inicio (evita confundir "Baja California" con "Baja California Sur")
  return [...states].sort((a, b) => b.length - a.length).find((s) => target.startsWith(strip(s))) || "";
}

/** Campos del formulario a partir de la respuesta de OpenStreetMap. */
function fieldsFromOsm(result, states) {
  const a = result.address || {};
  const street = [a.road || a.pedestrian || a.footway, a.house_number].filter(Boolean).join(" ");
  return {
    street,
    neighborhood: a.neighbourhood || a.suburb || a.quarter || a.residential || a.hamlet || "",
    postal_code: (a.postcode || "").replace(/\D/g, "").slice(0, 5),
    city: a.city || a.town || a.village || a.municipality || a.county || "",
    state: matchState(a.state, states),
    latitude: round6(Number(result.lat)),
    longitude: round6(Number(result.lon)),
  };
}

/**
 * Busca coordenadas con los campos separados (búsqueda estructurada, más precisa que texto libre)
 * y, si no encuentra, va quitando detalle: calle → colonia → código postal → ciudad.
 */
async function geocodeAddress(form) {
  const base = { country: "México", countrycodes: "mx", limit: "1", state: form.state, city: form.city };
  const attempts = [
    form.street && { ...base, street: form.street, postalcode: form.postal_code },
    form.street && { ...base, street: form.street },
    form.neighborhood && { q: [form.neighborhood, form.postal_code, form.city, form.state].filter(Boolean).join(", "), countrycodes: "mx", limit: "1" },
    form.postal_code && { ...base, postalcode: form.postal_code },
    base,
  ].filter(Boolean);
  for (const params of attempts) {
    const data = await nominatim("search", params);
    if (data[0]) return { lat: Number(data[0].lat), lng: Number(data[0].lon), precise: Boolean(params.street) };
    await new Promise((r) => setTimeout(r, 1000));
  }
  return null;
}

const round6 = (n) => Math.round(n * 1e6) / 1e6;

function ClickToMove({ onMove }) {
  useMapEvents({ click: (e) => onMove(e.latlng) });
  return null;
}

function Recenter({ point }) {
  const map = useMap();
  useEffect(() => {
    if (point) map.setView([point.lat, point.lng], Math.max(map.getZoom(), 16));
  }, [map, point]);
  return null;
}

/** Mapa para fijar la ubicación: se arrastra el pin o se hace clic en el mapa. */
function LocationPicker({ point, onChange }) {
  return (
    <div className="map-frame picker">
      <MapContainer center={point ? [point.lat, point.lng] : [31.69, -106.42]} zoom={point ? 16 : 11} scrollWheelZoom style={{ height: "100%" }}>
        <TileLayer url={TILE_URL} attribution={TILE_ATTRIBUTION} />
        <ClickToMove onMove={(ll) => onChange({ lat: ll.lat, lng: ll.lng })} />
        <Recenter point={point} />
        {point && (
          <Marker
            position={[point.lat, point.lng]}
            icon={pinIcon("pin", true)}
            draggable
            eventHandlers={{ dragend: (e) => onChange(e.target.getLatLng()) }}
          />
        )}
      </MapContainer>
    </div>
  );
}

/** Buscador con sugerencias: escribe la dirección completa y elige la correcta. */
function AddressSearch({ states, onPick }) {
  const [text, setText] = useState("");
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (text.trim().length < 6) {
      setResults([]);
      return undefined;
    }
    // Espera a que termine de escribir (y respeta el límite de 1 consulta por segundo)
    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        setResults(await nominatim("search", { q: text, countrycodes: "mx", limit: "5" }));
      } catch {
        setResults([]);
      } finally {
        setLoading(false);
      }
    }, 900);
    return () => clearTimeout(timer);
  }, [text]);

  return (
    <div className="address-search">
      <label htmlFor="a-search">Busca tu dirección</label>
      <div className="input-prefix">
        <span>
          <i className="fa-solid fa-magnifying-glass-location" aria-hidden="true" />
        </span>
        <input
          id="a-search"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Ej. Av. Tecnológico 3100, Ciudad Juárez"
          autoComplete="off"
        />
      </div>
      {loading && <small className="muted">Buscando…</small>}
      {results.length > 0 && (
        <ul className="address-suggestions" role="listbox">
          {results.map((r) => (
            <li key={r.place_id}>
              <button
                type="button"
                onClick={() => {
                  onPick(fieldsFromOsm(r, states));
                  setText("");
                  setResults([]);
                }}
              >
                <i className="fa-solid fa-location-dot" aria-hidden="true" /> {r.display_name}
              </button>
            </li>
          ))}
        </ul>
      )}
      <small className="hint">Al elegir una sugerencia se llenan los campos y el pin queda en el mismo lugar.</small>
    </div>
  );
}

/** Alta/edición de dirección con ubicación en el mapa. onSaved(address) recibe la dirección guardada. */
export default function AddressForm({ initial, onSaved, onCancel, compact }) {
  const meta = useMeta();
  const toast = useToast();
  const [form, setForm] = useState({ ...EMPTY, ...(initial || {}) });
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [locating, setLocating] = useState(false);
  const [pinAddress, setPinAddress] = useState(null); // Lo que dice el mapa en el punto del pin
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });
  const point = form.latitude != null ? { lat: Number(form.latitude), lng: Number(form.longitude) } : null;
  const states = meta?.states || [];

  // Al mover el pin a mano, preguntamos al mapa qué dirección hay ahí
  const setPoint = async ({ lat, lng }, { reverse = true } = {}) => {
    setForm((f) => ({ ...f, latitude: round6(lat), longitude: round6(lng) }));
    if (!reverse) return;
    try {
      const data = await nominatim("reverse", { lat: String(lat), lon: String(lng), zoom: "18" });
      setPinAddress(data && data.address ? { label: data.display_name, fields: fieldsFromOsm(data, states) } : null);
    } catch {
      setPinAddress(null);
    }
  };

  const applyFields = (fields) => {
    setForm((f) => ({ ...f, ...Object.fromEntries(Object.entries(fields).filter(([, v]) => v !== "" && v !== null)) }));
    setPinAddress(null);
  };

  const locate = async () => {
    if (!form.city || !form.state) return toast.error("Primero escribe ciudad y estado.");
    setLocating(true);
    try {
      const found = await geocodeAddress(form);
      if (found) {
        setPoint(found, { reverse: false });
        setPinAddress(null);
        toast.info(found.precise ? "Ubicación encontrada. Revisa que el pin esté en tu puerta." : "Encontramos la zona, no la calle exacta. Arrastra el pin a tu ubicación.");
      } else toast.error("No encontramos esa dirección. Haz clic en el mapa para marcarla.");
    } catch {
      toast.error("No se pudo consultar el mapa. Marca el punto a mano.");
    } finally {
      setLocating(false);
    }
  };

  const useMyLocation = () => {
    if (!navigator.geolocation) return toast.error("Tu navegador no permite obtener la ubicación.");
    navigator.geolocation.getCurrentPosition(
      (pos) => setPoint({ lat: pos.coords.latitude, lng: pos.coords.longitude }),
      () => toast.error("No diste permiso de ubicación.")
    );
  };

  const submit = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    setSaving(true);
    setErrors({});
    try {
      const payload = { ...form, label: form.label || "Principal" };
      // Si no la ubicó en el mapa, intentamos ubicarla automáticamente
      if (payload.latitude == null) {
        const found = await geocodeAddress(form).catch(() => null);
        if (found) Object.assign(payload, { latitude: round6(found.lat), longitude: round6(found.lng) });
      }
      const saved = initial?.id ? await addressApi.update(initial.id, payload) : await addressApi.create(payload);
      toast.success("Dirección guardada.");
      onSaved?.(saved);
    } catch (err) {
      setErrors(fieldErrors(err));
      toast.error(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    // div en lugar de form para poder usarlo dentro de otro formulario (asistente de publicación)
    <div className={`address-form ${compact ? "compact" : ""}`}>
      <AddressSearch states={states} onPick={applyFields} />
      <div className="grid-2">
        <Field label="Nombre de la dirección" htmlFor="a-label" hint="Ej. Yonke, Taller, Casa" error={errors.label}>
          <input id="a-label" value={form.label} onChange={set("label")} maxLength={60} />
        </Field>
        <Field label="Estado" htmlFor="a-state" error={errors.state}>
          <select id="a-state" value={form.state} onChange={set("state")} required>
            <option value="">Selecciona</option>
            {meta?.states.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </Field>
        <Field label="Ciudad o municipio" htmlFor="a-city" error={errors.city}>
          <input id="a-city" value={form.city} onChange={set("city")} required />
        </Field>
        <Field label="Colonia" htmlFor="a-col" optional error={errors.neighborhood}>
          <input id="a-col" value={form.neighborhood} onChange={set("neighborhood")} />
        </Field>
        <Field label="Calle y número" htmlFor="a-street" optional error={errors.street} hint="Solo la ve quien compra tu pieza.">
          <input id="a-street" value={form.street} onChange={set("street")} />
        </Field>
        <Field label="Código postal" htmlFor="a-cp" optional error={errors.postal_code}>
          <input id="a-cp" inputMode="numeric" maxLength={5} value={form.postal_code} onChange={(e) => setForm({ ...form, postal_code: e.target.value.replace(/\D/g, "") })} />
        </Field>
      </div>
      {!compact && (
        <Field label="Referencias" htmlFor="a-ref" optional>
          <input id="a-ref" value={form.references} onChange={set("references")} placeholder="Portón negro, frente a la gasolinera…" />
        </Field>
      )}

      <div className="field">
        <label>Ubicación en el mapa</label>
        <div className="row">
          <button type="button" className="btn btn-ghost btn-sm" onClick={locate} disabled={locating}>
            <i className="fa-solid fa-magnifying-glass-location" aria-hidden="true" /> {locating ? "Buscando…" : "Ubicar dirección"}
          </button>
          <button type="button" className="btn btn-ghost btn-sm" onClick={useMyLocation}>
            <i className="fa-solid fa-crosshairs" aria-hidden="true" /> Usar mi ubicación
          </button>
          {point && <small className="muted">Arrastra el pin o haz clic en el mapa para ajustarlo.</small>}
        </div>
        <LocationPicker point={point} onChange={setPoint} />
        {pinAddress && (
          <div className="pin-address">
            <span>
              <i className="fa-solid fa-map-pin" aria-hidden="true" /> El pin está en: <strong>{pinAddress.label}</strong>
            </span>
            <button type="button" className="btn btn-dark btn-sm" onClick={() => applyFields({ ...pinAddress.fields, latitude: form.latitude, longitude: form.longitude })}>
              Usar estos datos
            </button>
          </div>
        )}
        <small className="hint">
          Si es una tienda, el pin se muestra exacto. Si vendes a tu nombre, el público solo ve un área aproximada de 1 km.
        </small>
      </div>

      <div className="row-end">
        {onCancel && (
          <button type="button" className="btn btn-ghost" onClick={onCancel}>
            Cancelar
          </button>
        )}
        <button type="button" className="btn btn-dark" onClick={submit} disabled={saving || !form.state || !form.city}>
          {saving ? "Guardando…" : "Guardar dirección"}
        </button>
      </div>
    </div>
  );
}
