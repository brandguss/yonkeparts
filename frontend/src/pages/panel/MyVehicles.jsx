/** Panel: mis autos anunciados y formulario para anunciar/editar. */
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { errorMessage, fieldErrors } from "../../api/client";
import { addressApi, storeApi, vehicleApi } from "../../api/services";
import AddressForm from "../../components/AddressForm";
import { EmptyState, Field, Loader, StatusBadge } from "../../components/common";
import { useToast } from "../../context/ToastContext";
import { formatMoney } from "../../utils/format";
import useMeta from "../../utils/useMeta";

export default function MyVehicles() {
  const toast = useToast();
  const [data, setData] = useState(null);
  const load = () => vehicleApi.mine().then(setData);
  useEffect(() => {
    load();
  }, []);

  const setStatus = async (v, status) => {
    try {
      await vehicleApi.setStatus(v.id, status);
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  const remove = async (v) => {
    if (!window.confirm(`¿Eliminar el anuncio de ${v.title}?`)) return;
    await vehicleApi.remove(v.id);
    load();
  };

  if (!data) return <Loader />;
  return (
    <div className="stack">
      <div className="page-head">
        <h1>Mis autos en venta</h1>
        <Link to="/panel/autos/publicar" className="btn btn-accent">
          <i className="fa-solid fa-plus" aria-hidden="true" /> Anunciar auto
        </Link>
      </div>
      <p className="muted">Los anuncios de autos son publicidad: los interesados te contactan y ustedes cierran el trato.</p>
      {data.results.length === 0 ? (
        <EmptyState icon="fa-car-side" title="No tienes autos anunciados" action={<Link to="/panel/autos/publicar" className="btn btn-dark">Anunciar mi primer auto</Link>} />
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Auto</th>
                <th>Precio</th>
                <th>Estado</th>
                <th>Vistas</th>
                <th aria-label="Acciones" />
              </tr>
            </thead>
            <tbody>
              {data.results.map((v) => (
                <tr key={v.id}>
                  <td>
                    <div className="cell-part">
                      <div className="order-thumb">{v.main_image ? <img src={v.main_image} alt="" /> : <i className="fa-solid fa-car-side" aria-hidden="true" />}</div>
                      <div>
                        <Link to={`/autos/${v.id}`}>{v.title}</Link>
                        <small className="muted">{v.condition_label}</small>
                      </div>
                    </div>
                  </td>
                  <td>{formatMoney(v.price)}</td>
                  <td>
                    <StatusBadge status={v.status} label={v.status_label} />
                  </td>
                  <td>{v.views_count}</td>
                  <td className="row-actions">
                    <Link to={`/panel/autos/${v.id}/editar`} className="icon-btn" aria-label="Editar">
                      <i className="fa-solid fa-pen" aria-hidden="true" />
                    </Link>
                    {v.status === "activa" ? (
                      <>
                        <button className="icon-btn" onClick={() => setStatus(v, "pausada")} aria-label="Pausar">
                          <i className="fa-solid fa-pause" aria-hidden="true" />
                        </button>
                        <button className="icon-btn" onClick={() => setStatus(v, "vendida")} aria-label="Marcar vendido" title="Marcar vendido">
                          <i className="fa-solid fa-handshake" aria-hidden="true" />
                        </button>
                      </>
                    ) : (
                      <button className="icon-btn" onClick={() => setStatus(v, "activa")} aria-label="Activar">
                        <i className="fa-solid fa-play" aria-hidden="true" />
                      </button>
                    )}
                    <button className="icon-btn danger" onClick={() => remove(v)} aria-label="Eliminar">
                      <i className="fa-regular fa-trash-can" aria-hidden="true" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

const EMPTY = {
  make: "", model: "", year: "", version: "", mileage_km: "", transmission: "manual", fuel: "gasolina", body_type: "sedan",
  color: "", condition: "funcional", documents: "factura_original", price: "", negotiable: false, description: "", store: "", address: "",
};

export function VehicleListingForm() {
  const { id } = useParams();
  const editing = Boolean(id);
  const meta = useMeta();
  const toast = useToast();
  const navigate = useNavigate();
  const [vmeta, setVmeta] = useState(null);
  const [form, setForm] = useState(EMPTY);
  const [photos, setPhotos] = useState([]);
  const [existing, setExisting] = useState([]);
  const [stores, setStores] = useState([]);
  const [addresses, setAddresses] = useState([]);
  const [newAddress, setNewAddress] = useState(false);
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const loads = [vehicleApi.meta(), storeApi.mine(), addressApi.list()];
    if (editing) loads.push(vehicleApi.get(id));
    Promise.all(loads).then(([vm, st, ad, v]) => {
      setVmeta(vm);
      setStores(st.filter((s) => s.is_active));
      setAddresses(ad);
      if (v) {
        setForm({ ...EMPTY, ...Object.fromEntries(Object.keys(EMPTY).map((k) => [k, v[k] ?? ""])), make: v.make.id, store: v.store_id || "", address: v.address_id || "" });
        setExisting(v.images);
      } else if (ad.length === 1) setForm((f) => ({ ...f, address: ad[0].id }));
      setLoading(false);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const previews = useMemo(() => photos.map((f) => URL.createObjectURL(f)), [photos]);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setErrors({});
    const values = { ...form, uploaded_images: photos };
    const payload = editing ? values : Object.fromEntries(Object.entries(values).filter(([, v]) => v !== "" && !(Array.isArray(v) && !v.length)));
    try {
      const saved = editing ? await vehicleApi.update(id, payload) : await vehicleApi.create(payload);
      toast.success(editing ? "Anuncio actualizado." : "¡Tu auto ya está anunciado!");
      navigate(`/autos/${saved.id}`);
    } catch (err) {
      setErrors(fieldErrors(err));
      toast.error(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (loading || !meta || !vmeta) return <Loader />;
  const select = (key, options) => (
    <select id={`v-${key}`} value={form[key]} onChange={set(key)}>
      {options.map((o) => (
        <option key={o.value} value={o.value}>
          {o.label}
        </option>
      ))}
    </select>
  );

  return (
    <form className="stack wizard" onSubmit={submit}>
      <div className="page-head">
        <h1>{editing ? "Editar anuncio" : "Anunciar un auto"}</h1>
      </div>
      <div className="wizard-body">
        <h2>El auto</h2>
        <div className="grid-2">
          <Field label="Marca" htmlFor="v-make" error={errors.make}>
            <select id="v-make" value={form.make} onChange={set("make")} required>
              <option value="">Selecciona</option>
              {meta.makes.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Modelo" htmlFor="v-model" error={errors.model}>
            <input id="v-model" value={form.model} onChange={set("model")} required />
          </Field>
          <Field label="Año" htmlFor="v-year" error={errors.year}>
            <select id="v-year" value={form.year} onChange={set("year")} required>
              <option value="">Selecciona</option>
              {meta.years.map((y) => (
                <option key={y}>{y}</option>
              ))}
            </select>
          </Field>
          <Field label="Versión" htmlFor="v-version" optional>
            <input id="v-version" value={form.version} onChange={set("version")} />
          </Field>
          <Field label="Kilometraje" htmlFor="v-km" optional>
            <input id="v-km" type="number" min="0" value={form.mileage_km} onChange={set("mileage_km")} />
          </Field>
          <Field label="Color" htmlFor="v-color" optional>
            <input id="v-color" value={form.color} onChange={set("color")} />
          </Field>
          <Field label="Transmisión" htmlFor="v-transmission">{select("transmission", vmeta.transmissions)}</Field>
          <Field label="Combustible" htmlFor="v-fuel">{select("fuel", vmeta.fuels)}</Field>
          <Field label="Carrocería" htmlFor="v-body_type">{select("body_type", vmeta.bodies)}</Field>
          <Field label="Condición" htmlFor="v-condition" error={errors.condition}>{select("condition", vmeta.conditions)}</Field>
          <Field label="Documentación" htmlFor="v-documents" error={errors.documents} hint="Si no tiene documentos para circular, anúncialo como «Para piezas / desarme».">
            {select("documents", vmeta.documents)}
          </Field>
        </div>

        <h2>Precio y fotos</h2>
        <div className="grid-2">
          <Field label="Precio (MXN)" htmlFor="v-price" error={errors.price}>
            <div className="input-prefix">
              <span>$</span>
              <input id="v-price" type="number" min="1000" value={form.price} onChange={set("price")} required />
            </div>
          </Field>
          <label className="check" style={{ alignSelf: "end" }}>
            <input type="checkbox" checked={form.negotiable} onChange={set("negotiable")} /> Precio negociable
          </label>
        </div>
        <Field label="Fotos" error={errors.uploaded_images} hint="Hasta 12. Exterior, interior, motor y detalles.">
          <div className="photo-grid">
            {existing.map((img) => (
              <div key={img.id} className="photo-thumb">
                <img src={img.image} alt="" />
                <button type="button" onClick={async () => setExisting((await vehicleApi.deleteImage(id, img.id)).images)} aria-label="Quitar foto">
                  <i className="fa-solid fa-xmark" aria-hidden="true" />
                </button>
              </div>
            ))}
            {previews.map((src, i) => (
              <div key={src} className="photo-thumb">
                <img src={src} alt="" />
                <button type="button" onClick={() => setPhotos(photos.filter((_, j) => j !== i))} aria-label="Quitar foto">
                  <i className="fa-solid fa-xmark" aria-hidden="true" />
                </button>
              </div>
            ))}
            {existing.length + photos.length < 12 && (
              <label className="photo-drop">
                <i className="fa-solid fa-camera" aria-hidden="true" />
                <span>Agregar fotos</span>
                <input type="file" accept="image/*" multiple hidden onChange={(e) => setPhotos([...photos, ...[...e.target.files].slice(0, 12 - existing.length - photos.length)])} />
              </label>
            )}
          </div>
        </Field>
        <Field label="Descripción" htmlFor="v-desc" optional hint="Estado mecánico, detalles, servicios, por qué lo vendes.">
          <textarea id="v-desc" rows={4} value={form.description} onChange={set("description")} />
        </Field>

        <h2>Ubicación y contacto</h2>
        <Field label="Anunciar como">
          <select value={form.store} onChange={(e) => {
            const store = stores.find((s) => String(s.id) === e.target.value);
            setForm({ ...form, store: e.target.value, address: form.address || store?.address_detail?.id || "" });
          }}>
            <option value="">A mi nombre</option>
            {stores.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </Field>
        <Field label="¿Dónde se puede ver?" error={errors.address}>
          {!newAddress && addresses.length > 0 && (
            <div className="row">
              <select value={form.address} onChange={set("address")}>
                <option value="">Selecciona una dirección</option>
                {addresses.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.label} – {a.city}
                  </option>
                ))}
              </select>
              <button type="button" className="btn btn-ghost" onClick={() => setNewAddress(true)}>
                Nueva
              </button>
            </div>
          )}
          {(newAddress || addresses.length === 0) && (
            <AddressForm
              compact
              onCancel={addresses.length ? () => setNewAddress(false) : undefined}
              onSaved={(a) => {
                setAddresses([a, ...addresses]);
                setForm({ ...form, address: a.id });
                setNewAddress(false);
              }}
            />
          )}
        </Field>
        <p className="muted small">
          Los interesados te contactarán por el WhatsApp de tu perfil o de tu tienda. Al anunciar declaras que eres dueño del auto o estás
          autorizado para venderlo (<Link to="/terminos#9-clasificados-de-autos" target="_blank">Términos, sección 9</Link>).
        </p>
        {errors.non_field_errors && <p className="form-error">{errors.non_field_errors}</p>}
        <div className="wizard-nav">
          <Link to="/panel/autos" className="btn btn-ghost">
            Cancelar
          </Link>
          <button className="btn btn-accent btn-lg" disabled={saving}>
            {saving ? "Guardando…" : editing ? "Guardar cambios" : "Publicar anuncio"}
          </button>
        </div>
      </div>
    </form>
  );
}
