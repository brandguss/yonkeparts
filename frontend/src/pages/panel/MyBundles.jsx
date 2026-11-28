/** Mis paquetes: el vendedor junta varias piezas (ej. aceite + filtro + bujías) y les pone un precio. */
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage, fieldErrors } from "../../api/client";
import { bundleApi, catalogApi, storeApi } from "../../api/services";
import { EmptyState, Field, Loader, Modal, StatusBadge } from "../../components/common";
import MoneyInput from "../../components/MoneyInput";
import { SoldOutsideModal, asSoldProduct } from "../../components/inventory";
import { useToast } from "../../context/ToastContext";
import { formatMoney } from "../../utils/format";
import { useProtectedPayment } from "../../utils/config";

const EMPTY = { title: "", description: "", price: "", store: "", status: "activo", accepts_online_payment: "", items: [] };

function BundleForm({ bundle, stores, onSaved, onClose }) {
  const protectedPayment = useProtectedPayment();
  const toast = useToast();
  const [form, setForm] = useState(
    bundle
      ? {
          title: bundle.title,
          description: bundle.description,
          price: String(bundle.price),
          store: bundle.store?.id || "",
          status: bundle.status,
          accepts_online_payment: bundle.accepts_online_payment === null ? "" : String(bundle.accepts_online_payment),
          items: bundle.items.map((i) => ({ part: i.part, quantity: i.quantity, title: i.title, price: i.price, stock: i.stock })),
        }
      : { ...EMPTY, store: stores[0]?.id || "" }
  );
  const [parts, setParts] = useState(null);
  const [search, setSearch] = useState("");
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);

  // Piezas que se pueden incluir: las del mismo lugar (tienda elegida o a mi nombre) con existencia
  useEffect(() => {
    setParts(null);
    catalogApi.myParts({ page_size: 200 }).then((d) => setParts(d.results || d));
  }, []);

  const candidates = useMemo(() => {
    if (!parts) return [];
    const storeId = form.store ? Number(form.store) : null;
    return parts.filter(
      (p) =>
        (p.store?.id || null) === storeId &&
        ["activa", "pausada"].includes(p.status) &&
        p.stock > 0 &&
        !form.items.some((i) => i.part === p.id) &&
        p.title.toLowerCase().includes(search.toLowerCase())
    );
  }, [parts, form.store, form.items, search]);

  const regular = form.items.reduce((sum, i) => sum + Number(i.price) * i.quantity, 0);
  const savings = regular - Number(form.price || 0);
  const canMake = form.items.length ? Math.min(...form.items.map((i) => Math.floor(i.stock / i.quantity))) : 0;

  const addPart = (p) => setForm({ ...form, items: [...form.items, { part: p.id, quantity: 1, title: p.title, price: p.final_price, stock: p.stock }] });
  const setQty = (id, quantity) => setForm({ ...form, items: form.items.map((i) => (i.part === id ? { ...i, quantity } : i)) });
  const removePart = (id) => setForm({ ...form, items: form.items.filter((i) => i.part !== id) });

  const submit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setErrors({});
    const payload = {
      ...form,
      store: form.store || null,
      accepts_online_payment: form.accepts_online_payment === "" ? null : form.accepts_online_payment === "true",
      items: form.items.map(({ part, quantity }) => ({ part, quantity })),
    };
    try {
      const saved = bundle ? await bundleApi.update(bundle.id, payload) : await bundleApi.create(payload);
      toast.success(bundle ? "Paquete actualizado." : "Paquete publicado.");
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
      <Field label="Nombre del paquete" htmlFor="bd-title" error={errors.title}>
        <input id="bd-title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} maxLength={120} required placeholder="Afinación básica Tsuru" />
      </Field>
      <div className="grid-2">
        <Field label="Publicar en" htmlFor="bd-store" error={errors.store}>
          <select id="bd-store" value={form.store} disabled={Boolean(bundle)} onChange={(e) => setForm({ ...form, store: e.target.value, items: [] })}>
            <option value="">A mi nombre</option>
            {stores.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
        </Field>
        {protectedPayment && (
        <Field label="Forma de pago" htmlFor="bd-pay">
          <select id="bd-pay" value={form.accepts_online_payment} onChange={(e) => setForm({ ...form, accepts_online_payment: e.target.value })}>
            <option value="">Como mi tienda o perfil</option>
            <option value="false">Pago por fuera</option>
            <option value="true">Pago en línea (Pago protegido)</option>
          </select>
        </Field>
        )}
      </div>

      <Field label="Piezas del paquete" error={errors.items}>
        {form.items.length > 0 && (
          <ul className="bundle-editor">
            {form.items.map((i) => (
              <li key={i.part}>
                <span className="grow">
                  <strong>{i.title}</strong>
                  <small className="muted">{formatMoney(i.price)} c/u · {i.stock} en existencia</small>
                </span>
                <input type="number" min={1} max={i.stock} value={i.quantity} onChange={(e) => setQty(i.part, Math.max(1, Number(e.target.value)))} aria-label={`Cantidad de ${i.title}`} />
                <button type="button" className="icon-btn danger" onClick={() => removePart(i.part)} aria-label={`Quitar ${i.title}`}>
                  <i className="fa-solid fa-xmark" aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        )}
        <input placeholder="Busca entre tus piezas para agregarlas…" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Buscar pieza" />
        {!parts ? (
          <Loader />
        ) : (
          <ul className="bundle-candidates">
            {candidates.slice(0, 8).map((p) => (
              <li key={p.id}>
                <button type="button" onClick={() => addPart(p)}>
                  <i className="fa-solid fa-plus" aria-hidden="true" /> {p.title} <small className="muted">· {formatMoney(p.final_price)}</small>
                </button>
              </li>
            ))}
            {candidates.length === 0 && <li className="muted small">No hay más piezas con existencia {form.store ? "en esta tienda" : "a tu nombre"}.</li>}
          </ul>
        )}
      </Field>

      <div className="grid-2">
        <Field label="Precio del paquete" htmlFor="bd-price" error={errors.price}>
          <MoneyInput id="bd-price" value={form.price} onValue={(price) => setForm({ ...form, price })} required />
        </Field>
        <div className="bundle-math">
          <span>Por separado: <strong>{formatMoney(regular)}</strong></span>
          <span className={savings > 0 ? "ok" : ""}>{savings > 0 ? `El cliente ahorra ${formatMoney(savings)}` : "Ponle un precio menor para que se note el ahorro"}</span>
          <span>Puedes vender {canMake} paquete{canMake === 1 ? "" : "s"} con tu existencia actual</span>
        </div>
      </div>
      <Field label="Descripción" htmlFor="bd-desc" optional>
        <textarea id="bd-desc" rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="Para qué autos sirve, si incluye mano de obra, garantía…" />
      </Field>
      {bundle && (
        <label className="check">
          <input type="checkbox" checked={form.status === "activo"} onChange={(e) => setForm({ ...form, status: e.target.checked ? "activo" : "pausado" })} /> Paquete activo
        </label>
      )}
      <div className="row-end">
        <button type="button" className="btn btn-ghost" onClick={onClose}>Cancelar</button>
        <button className="btn btn-accent" disabled={saving || form.items.length < 2}>
          {saving ? "Guardando…" : bundle ? "Guardar cambios" : "Publicar paquete"}
        </button>
      </div>
    </form>
  );
}

export default function MyBundles() {
  const toast = useToast();
  const [bundles, setBundles] = useState(null);
  const [stores, setStores] = useState([]);
  const [editing, setEditing] = useState(undefined); // undefined = cerrado, null = nuevo
  const [selling, setSelling] = useState(null);

  const load = () => bundleApi.mine().then(setBundles);
  useEffect(() => {
    load();
    storeApi.mine().then((s) => setStores(s.filter((x) => x.is_active)));
  }, []);

  const remove = async (b) => {
    if (!window.confirm(`¿Eliminar el paquete «${b.title}»? Las piezas siguen publicadas.`)) return;
    try {
      await bundleApi.remove(b.id);
      toast.success("Paquete eliminado.");
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Mis paquetes</h1>
          <p className="muted">Junta piezas que se compran juntas y ponles un precio. Al venderse, se descuenta la existencia de cada pieza.</p>
        </div>
        <button className="btn btn-accent" onClick={() => setEditing(null)}>
          <i className="fa-solid fa-plus" aria-hidden="true" /> Nuevo paquete
        </button>
      </div>

      {!bundles ? (
        <Loader />
      ) : bundles.length === 0 ? (
        <EmptyState icon="fa-boxes-packing" title="Aún no tienes paquetes" action={<button className="btn btn-dark" onClick={() => setEditing(null)}>Armar mi primer paquete</button>}>
          Ejemplo: «Afinación básica» con aceite, filtro y bujías a un precio menor que por separado.
        </EmptyState>
      ) : (
        <div className="table-wrap">
          <table className="table parts-table">
            <thead>
              <tr>
                <th className="col-part">Paquete</th>
                <th className="num col-price">Precio</th>
                <th className="num col-price">Disponibles</th>
                <th className="col-status">Estado</th>
                <th className="col-small" aria-label="Acciones" />
              </tr>
            </thead>
            <tbody>
              {bundles.map((b) => (
                <tr key={b.id} className={b.status === "activo" ? "" : "row-muted"}>
                  <td>
                    <div className="cell-part">
                      <div className="order-thumb">{b.main_image ? <img src={b.main_image} alt="" /> : <i className="fa-solid fa-boxes-packing" aria-hidden="true" />}</div>
                      <div className="cell-text">
                        <Link to={`/paquetes/${b.id}`} className="cell-title">{b.title}</Link>
                        <small className="muted cell-sub">{b.items.map((i) => `${i.quantity > 1 ? i.quantity + "× " : ""}${i.title}`).join(" + ")}</small>
                      </div>
                    </div>
                  </td>
                  <td className="num">{formatMoney(b.price)}</td>
                  <td className="num">{b.available_quantity}</td>
                  <td>
                    <StatusBadge
                      status={b.status === "activo" && b.available_quantity ? "activa" : "pausada"}
                      label={b.status === "activo" ? (b.available_quantity ? "Activo" : "Sin existencia") : "Pausado"}
                    />
                  </td>
                  <td className="row-actions">
                    {b.available_quantity > 0 && (
                      <button className="icon-btn sold-btn" onClick={() => setSelling(asSoldProduct(b, "bundle"))} aria-label="Vendí por fuera" title="Vendí por fuera">
                        <i className="fa-solid fa-handshake" aria-hidden="true" />
                      </button>
                    )}
                    <button className="icon-btn" onClick={() => setEditing(b)} aria-label="Editar"><i className="fa-solid fa-pen" aria-hidden="true" /></button>
                    <button className="icon-btn danger" onClick={() => remove(b)} aria-label="Eliminar"><i className="fa-regular fa-trash-can" aria-hidden="true" /></button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {selling && <SoldOutsideModal product={selling} onClose={() => setSelling(null)} onDone={load} />}
      <Modal open={editing !== undefined} onClose={() => setEditing(undefined)} title={editing ? "Editar paquete" : "Nuevo paquete"}>
        {editing !== undefined && (
          <BundleForm
            bundle={editing}
            stores={stores}
            onClose={() => setEditing(undefined)}
            onSaved={() => {
              setEditing(undefined);
              load();
            }}
          />
        )}
      </Modal>
    </div>
  );
}
