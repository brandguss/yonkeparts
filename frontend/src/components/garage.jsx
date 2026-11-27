/** Componentes del garage: formulario de auto, selector "mi carro" y botón para crear alertas. */
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage, fieldErrors } from "../api/client";
import { alertApi, garageApi } from "../api/services";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import useMeta from "../utils/useMeta";
import { Field, Modal } from "./common";

/** Lista del garage del usuario (vacía si no hay sesión). */
export function useGarage() {
  const { user } = useAuth();
  const [vehicles, setVehicles] = useState(null);
  const reload = () => (user ? garageApi.list().then(setVehicles).catch(() => setVehicles([])) : setVehicles([]));
  useEffect(() => {
    reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id]);
  return { vehicles, reload };
}

const EMPTY = { make: "", model: "", year: "", version: "", engine: "", color: "", nickname: "", vin: "", photo: null, is_primary: false };

export function VehicleForm({ vehicle, onSaved, onCancel }) {
  const meta = useMeta();
  const toast = useToast();
  const [form, setForm] = useState(
    vehicle ? { ...EMPTY, ...Object.fromEntries(Object.keys(EMPTY).map((k) => [k, vehicle[k] ?? ""])), photo: null } : EMPTY
  );
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const preview = useMemo(() => (form.photo ? URL.createObjectURL(form.photo) : vehicle?.photo), [form.photo, vehicle]);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setErrors({});
    const payload = { ...form, vin: form.vin.toUpperCase() };
    if (!payload.photo) delete payload.photo;
    try {
      const saved = vehicle ? await garageApi.update(vehicle.id, payload) : await garageApi.create(payload);
      toast.success(vehicle ? "Auto actualizado." : "Auto agregado a tu garage.");
      onSaved(saved);
    } catch (err) {
      setErrors(fieldErrors(err));
      toast.error(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="stack" onSubmit={submit}>
      <div className="grid-2">
        <Field label="Marca" htmlFor="g-make" error={errors.make}>
          <select id="g-make" value={form.make} onChange={set("make")} required>
            <option value="">Selecciona</option>
            {meta?.makes.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Modelo" htmlFor="g-model" error={errors.model}>
          <input id="g-model" value={form.model} onChange={set("model")} placeholder="Tsuru, Jetta, Silverado…" required />
        </Field>
        <Field label="Año" htmlFor="g-year" error={errors.year}>
          <select id="g-year" value={form.year} onChange={set("year")} required>
            <option value="">Selecciona</option>
            {meta?.years.map((y) => (
              <option key={y}>{y}</option>
            ))}
          </select>
        </Field>
        <Field label="Versión" htmlFor="g-version" optional>
          <input id="g-version" value={form.version} onChange={set("version")} placeholder="GSII, Sport, LT…" />
        </Field>
        <Field label="Motor" htmlFor="g-engine" optional>
          <input id="g-engine" value={form.engine} onChange={set("engine")} placeholder="1.6L" />
        </Field>
        <Field label="Color" htmlFor="g-color" optional>
          <input id="g-color" value={form.color} onChange={set("color")} />
        </Field>
        <Field label="Apodo" htmlFor="g-nick" optional hint="Cómo le dices a tu carro.">
          <input id="g-nick" value={form.nickname} onChange={set("nickname")} maxLength={40} />
        </Field>
        <Field label="NIV / VIN" htmlFor="g-vin" optional error={errors.vin} hint="17 caracteres. Es privado: solo tú lo ves.">
          <input id="g-vin" value={form.vin} maxLength={17} onChange={(e) => setForm({ ...form, vin: e.target.value.toUpperCase() })} />
        </Field>
      </div>
      <Field label="Foto" htmlFor="g-photo" optional>
        <div className="row">
          {preview && <img src={preview} alt="" className="garage-thumb" />}
          <input id="g-photo" type="file" accept="image/*" onChange={(e) => setForm({ ...form, photo: e.target.files[0] })} />
        </div>
      </Field>
      <label className="check">
        <input type="checkbox" checked={!!form.is_primary} onChange={(e) => setForm({ ...form, is_primary: e.target.checked })} /> Es mi auto principal
      </label>
      <div className="row-end">
        {onCancel && (
          <button type="button" className="btn btn-ghost" onClick={onCancel}>
            Cancelar
          </button>
        )}
        <button className="btn btn-dark" disabled={saving}>
          {saving ? "Guardando…" : vehicle ? "Guardar cambios" : "Agregar a mi garage"}
        </button>
      </div>
    </form>
  );
}

/**
 * Selector "Buscar para mi carro". onPick(params) recibe {make, model, year}.
 * Si no hay autos, ofrece agregar uno sin salir de la página.
 */
export function VehiclePicker({ onPick, activeParams, variant = "chips" }) {
  const { user } = useAuth();
  const { vehicles, reload } = useGarage();
  const [adding, setAdding] = useState(false);
  if (!user || vehicles === null) return null;

  const isActive = (v) =>
    activeParams &&
    activeParams.make === v.search_params.make &&
    String(activeParams.year) === String(v.search_params.year) &&
    (activeParams.model || "").toLowerCase() === v.search_params.model.toLowerCase();

  return (
    <div className={`vehicle-picker ${variant}`}>
      <span className="vp-label">
        <i className="fa-solid fa-car" aria-hidden="true" /> {vehicles.length ? "Buscar para:" : "¿Buscas para tu carro?"}
      </span>
      {vehicles.map((v) => (
        <button key={v.id} type="button" className={`vp-chip ${isActive(v) ? "active" : ""}`} onClick={() => onPick(isActive(v) ? null : v.search_params)}>
          {v.is_primary && <i className="fa-solid fa-star" aria-hidden="true" />} {v.label}
        </button>
      ))}
      <button type="button" className="vp-chip add" onClick={() => setAdding(true)}>
        <i className="fa-solid fa-plus" aria-hidden="true" /> {vehicles.length ? "Otro" : "Agregar mi carro"}
      </button>
      {vehicles.length > 0 && (
        <Link to="/panel/garage" className="vp-manage">
          Mi garage
        </Link>
      )}
      <Modal open={adding} onClose={() => setAdding(false)} title="Agregar auto a mi garage">
        {adding && (
          <VehicleForm
            onCancel={() => setAdding(false)}
            onSaved={(v) => {
              setAdding(false);
              reload();
              onPick(v.search_params);
            }}
          />
        )}
      </Modal>
    </div>
  );
}

/** Guarda los filtros actuales como alerta de búsqueda. */
export function CreateAlertButton({ params, suggestedName }) {
  const { user } = useAuth();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [email, setEmail] = useState(true);
  const [busy, setBusy] = useState(false);

  const filters = Object.fromEntries(Object.entries(params).filter(([k, v]) => v && !["page", "ordering", "vista"].includes(k)));
  const disabled = !Object.keys(filters).length;

  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await alertApi.create({ name: name || suggestedName || "Mi alerta", params: filters, notify_email: email });
      toast.success("Alerta creada. Te avisaremos cuando se publique algo así.");
      setOpen(false);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (!user) return null;
  return (
    <>
      <button
        className="btn btn-ghost btn-sm alert-btn"
        onClick={() => {
          setName(suggestedName || "");
          setOpen(true);
        }}
        disabled={disabled}
        title={disabled ? "Primero elige algún filtro o escribe qué buscas" : "Avísame cuando publiquen algo así"}
      >
        <i className="fa-solid fa-bell" aria-hidden="true" /> Crear alerta
      </button>
      <Modal open={open} onClose={() => setOpen(false)} title="Avísame cuando aparezca">
        <form className="stack" onSubmit={save}>
          <p className="muted">Te notificaremos cada vez que alguien publique una pieza con estos filtros:</p>
          <div className="row">
            {Object.entries(filters).map(([k, v]) => (
              <span key={k} className="badge badge-teal">
                {v}
              </span>
            ))}
          </div>
          <Field label="Nombre de la alerta" htmlFor="al-name">
            <input id="al-name" value={name} onChange={(e) => setName(e.target.value)} maxLength={80} placeholder="Ej. Faro para mi Jetta" />
          </Field>
          <label className="check">
            <input type="checkbox" checked={email} onChange={(e) => setEmail(e.target.checked)} /> Avisarme también por correo
          </label>
          <div className="row-end">
            <button type="button" className="btn btn-ghost" onClick={() => setOpen(false)}>
              Cancelar
            </button>
            <button className="btn btn-accent" disabled={busy}>
              <i className="fa-solid fa-bell" aria-hidden="true" /> Crear alerta
            </button>
          </div>
        </form>
      </Modal>
    </>
  );
}
