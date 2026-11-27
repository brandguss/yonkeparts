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

/** Busca coordenadas con Nominatim (OpenStreetMap). Uso ligero: 1 consulta por clic. */
async function geocode(parts) {
  const q = parts.filter(Boolean).join(", ");
  const url = `https://nominatim.openstreetmap.org/search?format=json&limit=1&countrycodes=mx&accept-language=es&q=${encodeURIComponent(q)}`;
  const res = await fetch(url, { headers: { Accept: "application/json" } });
  const data = await res.json();
  return data[0] ? { lat: Number(data[0].lat), lng: Number(data[0].lon) } : null;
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

/** Alta/edición de dirección con ubicación en el mapa. onSaved(address) recibe la dirección guardada. */
export default function AddressForm({ initial, onSaved, onCancel, compact }) {
  const meta = useMeta();
  const toast = useToast();
  const [form, setForm] = useState({ ...EMPTY, ...(initial || {}) });
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [locating, setLocating] = useState(false);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });
  const point = form.latitude != null ? { lat: Number(form.latitude), lng: Number(form.longitude) } : null;
  const setPoint = ({ lat, lng }) => setForm((f) => ({ ...f, latitude: round6(lat), longitude: round6(lng) }));

  const locate = async () => {
    if (!form.city || !form.state) return toast.error("Primero escribe ciudad y estado.");
    setLocating(true);
    try {
      const found =
        (await geocode([form.street, form.neighborhood, form.postal_code, form.city, form.state])) ||
        (await geocode([form.neighborhood, form.city, form.state])) ||
        (await geocode([form.city, form.state]));
      if (found) {
        setPoint(found);
        toast.info("Ubicación encontrada. Ajusta el pin si hace falta.");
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
        const found = await geocode([form.street, form.neighborhood, form.city, form.state]).catch(() => null);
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
