import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage, fieldErrors } from "../../api/client";
import { addressApi, storeApi } from "../../api/services";
import AddressForm from "../../components/AddressForm";
import { EmptyState, Field, Loader, Modal, VerifiedBadge } from "../../components/common";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import ProtectedPaymentToggle from "../../components/ProtectedPaymentToggle";

const EMPTY = { name: "", description: "", phone: "", whatsapp: "", email: "", address: "", logo: null, banner: null, accepts_online_payment: false };

function StoreForm({ store, addresses, onAddressCreated, onSaved, onCancel }) {
  const toast = useToast();
  const [form, setForm] = useState(
    store
      ? { ...EMPTY, ...Object.fromEntries(Object.keys(EMPTY).map((k) => [k, store[k] ?? ""])), address: store.address_detail?.id || "", logo: null, banner: null, accepts_online_payment: !!store.accepts_online_payment }
      : EMPTY
  );
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [newAddress, setNewAddress] = useState(false);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setErrors({});
    const payload = { ...form };
    if (!payload.logo) delete payload.logo;
    if (!payload.banner) delete payload.banner;
    try {
      const saved = store ? await storeApi.update(store.slug, payload) : await storeApi.create(payload);
      toast.success(store ? "Tienda actualizada." : "¡Tienda creada!");
      onSaved(saved);
    } catch (err) {
      setErrors(fieldErrors(err));
      toast.error(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={submit} className="stack">
      <Field label="Nombre de la tienda" htmlFor="s-name" error={errors.name}>
        <input id="s-name" value={form.name} onChange={set("name")} maxLength={80} required />
      </Field>
      <Field label="Descripción" htmlFor="s-desc" optional>
        <textarea id="s-desc" rows={3} value={form.description} onChange={set("description")} placeholder="Qué vendes, horarios, garantías…" />
      </Field>
      <div className="grid-2">
        <Field label="Teléfono" htmlFor="s-phone" optional error={errors.phone}>
          <input id="s-phone" inputMode="tel" value={form.phone} onChange={set("phone")} />
        </Field>
        <Field label="WhatsApp" htmlFor="s-wa" optional error={errors.whatsapp}>
          <input id="s-wa" inputMode="tel" value={form.whatsapp} onChange={set("whatsapp")} placeholder="10 dígitos" />
        </Field>
        <Field label="Logo" htmlFor="s-logo" optional>
          <input id="s-logo" type="file" accept="image/*" onChange={(e) => setForm({ ...form, logo: e.target.files[0] })} />
        </Field>
        <Field label="Portada" htmlFor="s-banner" optional>
          <input id="s-banner" type="file" accept="image/*" onChange={(e) => setForm({ ...form, banner: e.target.files[0] })} />
        </Field>
      </div>
      <ProtectedPaymentToggle
        checked={form.accepts_online_payment}
        onChange={(v) => setForm({ ...form, accepts_online_payment: v })}
        who="los clientes de tu tienda"
      />
      <Field label="Dirección de la tienda" htmlFor="s-addr" error={errors.address} hint="Se usará por defecto al publicar piezas en esta tienda.">
        {newAddress ? (
          <AddressForm
            compact
            onCancel={() => setNewAddress(false)}
            onSaved={(a) => {
              onAddressCreated(a);
              setForm({ ...form, address: a.id });
              setNewAddress(false);
            }}
          />
        ) : (
          <div className="row">
            <select id="s-addr" value={form.address} onChange={set("address")}>
              <option value="">Sin dirección</option>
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
      </Field>
      {errors.non_field_errors && <p className="form-error">{errors.non_field_errors}</p>}
      <div className="row-end">
        <button type="button" className="btn btn-ghost" onClick={onCancel}>
          Cancelar
        </button>
        <button className="btn btn-dark" disabled={saving}>
          {saving ? "Guardando…" : store ? "Guardar cambios" : "Crear tienda"}
        </button>
      </div>
    </form>
  );
}

export default function MyStores() {
  const { refreshUser } = useAuth();
  const toast = useToast();
  const [stores, setStores] = useState(null);
  const [addresses, setAddresses] = useState([]);
  const [editing, setEditing] = useState(undefined); // undefined = cerrado, null = nueva, objeto = editar

  const load = () => storeApi.mine().then(setStores);
  useEffect(() => {
    load();
    addressApi.list().then(setAddresses);
  }, []);

  const remove = async (store) => {
    if (!window.confirm(`¿Eliminar la tienda «${store.name}»? Sus piezas quedarán publicadas a tu nombre.`)) return;
    try {
      await storeApi.remove(store.slug);
      toast.success("Tienda eliminada.");
      load();
      refreshUser();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  if (!stores) return <Loader />;

  return (
    <div className="stack">
      <div className="page-head">
        <h1>Mis tiendas</h1>
        <button className="btn btn-accent" onClick={() => setEditing(null)}>
          <i className="fa-solid fa-plus" aria-hidden="true" /> Nueva tienda
        </button>
      </div>
      <p className="muted">Puedes tener varias tiendas (por ejemplo, un yonke y un taller). Cada una tiene su propio catálogo, dirección y página pública.</p>

      {stores.length === 0 ? (
        <EmptyState icon="fa-store" title="Aún no tienes tiendas" action={<button className="btn btn-dark" onClick={() => setEditing(null)}>Crear mi primera tienda</button>}>
          No es obligatorio: también puedes vender piezas a tu nombre.
        </EmptyState>
      ) : (
        <div className="store-cards">
          {stores.map((s) => (
            <article key={s.id} className={`store-card ${s.is_active ? "" : "inactive"}`}>
              <div className="store-logo">{s.logo ? <img src={s.logo} alt="" /> : <i className="fa-solid fa-store" aria-hidden="true" />}</div>
              <div className="store-card-body">
                <h3>
                  {s.name} {(s.is_verified || s.is_official) && <VerifiedBadge official={s.is_official} />}
                </h3>
                <small className="muted">
                  {s.parts_count} piezas activas{s.address_detail && ` · ${s.address_detail.city}`}
                  {!s.is_active && " · Desactivada por administración"}
                </small>
              </div>
              <div className="row-actions">
                <Link to={`/tiendas/${s.slug}`} className="icon-btn" aria-label="Ver tienda">
                  <i className="fa-regular fa-eye" aria-hidden="true" />
                </Link>
                <button className="icon-btn" onClick={() => setEditing(s)} aria-label="Editar">
                  <i className="fa-solid fa-pen" aria-hidden="true" />
                </button>
                <button className="icon-btn danger" onClick={() => remove(s)} aria-label="Eliminar">
                  <i className="fa-regular fa-trash-can" aria-hidden="true" />
                </button>
              </div>
            </article>
          ))}
        </div>
      )}

      <Modal open={editing !== undefined} onClose={() => setEditing(undefined)} title={editing ? "Editar tienda" : "Nueva tienda"}>
        {editing !== undefined && (
          <StoreForm
            store={editing}
            addresses={addresses}
            onAddressCreated={(a) => setAddresses([a, ...addresses])}
            onCancel={() => setEditing(undefined)}
            onSaved={() => {
              setEditing(undefined);
              load();
              refreshUser();
            }}
          />
        )}
      </Modal>
    </div>
  );
}
