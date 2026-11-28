import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { errorMessage, fieldErrors } from "../../api/client";
import { addressApi, catalogApi, offerApi, storeApi, teamApi } from "../../api/services";
import AddressForm from "../../components/AddressForm";
import MoneyInput from "../../components/MoneyInput";
import { Field, Loader } from "../../components/common";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { formatMoney } from "../../utils/format";
import useMeta from "../../utils/useMeta";
import { useProtectedPayment } from "../../utils/config";

const STEPS = ["La pieza", "El vehículo", "Precio y ubicación"];
const MAX_PHOTOS = 8;

const EMPTY = {
  title: "",
  category: "",
  condition: "usado",
  make: "",
  vehicle_model: "",
  year_from: "",
  year_to: "",
  engine: "",
  part_number: "",
  position: "",
  description: "",
  price: "",
  stock: 1,
  store: "",
  address: "",
  // "" = como la tienda o mi perfil · "true" = en línea (Pago protegido) · "false" = pago por fuera
  accepts_online_payment: "",
};

const PAYMENT_OPTIONS = [
  ["", "Como mi tienda o perfil", "Usa el ajuste de Pago protegido de la tienda o de tu perfil.", "fa-sliders"],
  ["false", "Pago por fuera", "El comprador te contacta y acuerdan efectivo o transferencia.", "fa-handshake"],
  ["true", "Pago en línea", "Además del contacto, puede pagar con Pago protegido y recoger con QR.", "fa-shield-halved"],
];

/**
 * Publicar / editar pieza en 3 pasos cortos.
 * Solo son obligatorios: título, categoría, precio y ubicación. Todo lo demás ayuda a encontrarla.
 */
export default function PartWizard() {
  const protectedPayment = useProtectedPayment();
  const { id } = useParams();
  const [query] = useSearchParams();
  const editing = Boolean(id);
  const meta = useMeta();
  const toast = useToast();
  const { user } = useAuth();
  const navigate = useNavigate();

  const [step, setStep] = useState(0);
  const [form, setForm] = useState(EMPTY);
  const [universal, setUniversal] = useState(false);
  const [photos, setPhotos] = useState([]); // archivos nuevos
  const [existing, setExisting] = useState([]); // fotos ya guardadas (edición)
  // Oferta de la pieza (antes era una página aparte): % de descuento y fecha de fin opcional
  const [offer, setOffer] = useState({ id: null, percent: "", ends: "" });
  const [stores, setStores] = useState([]);
  const [addresses, setAddresses] = useState([]);
  const [newAddress, setNewAddress] = useState(false);
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const loads = [storeApi.mine(), addressApi.list(), teamApi.myWork().catch(() => ({ stores: [] }))];
    if (editing) loads.push(catalogApi.part(id));
    Promise.all(loads)
      .then(([myStores, myAddresses, work, part]) => {
        // Tiendas propias + tiendas donde tengo el privilegio de publicar piezas
        const teamStores = work.stores
          .filter((m) => m.can_manage_parts)
          .map((m) => ({ id: m.store.id, slug: m.store.slug, name: m.store.name, owner: m.owner, team: true }));
        const all = [...myStores.filter((s) => s.is_active), ...teamStores];
        setStores(all);
        setAddresses(myAddresses);
        const preset = all.find((s) => s.slug === query.get("tienda"));
        if (!part && preset) setForm((f) => ({ ...f, store: preset.id, address: preset.address_detail?.id || "" }));
        if (part) {
          setForm({
            ...EMPTY,
            ...Object.fromEntries(Object.keys(EMPTY).map((k) => [k, part[k] ?? ""])),
            category: part.category?.id || "",
            make: part.make?.id || "",
            store: part.store_id || "",
            address: part.address_id || "",
            accepts_online_payment: part.accepts_online_payment === null || part.accepts_online_payment === undefined ? "" : String(part.accepts_online_payment),
          });
          setUniversal(!part.make && !part.vehicle_model);
          setExisting(part.images);
          offerApi.list({ part: part.id, is_active: true }).then((res) => {
            const current = (res.results || res).find((o) => o.is_current) || (res.results || res)[0];
            if (current) setOffer({ id: current.id, percent: String(current.discount_percent), ends: current.ends_at ? current.ends_at.slice(0, 10) : "" });
          }).catch(() => {});
        } else if (myAddresses.length === 1) {
          setForm((f) => ({ ...f, address: myAddresses[0].id }));
        }
      })
      .catch((err) => toast.error(errorMessage(err)))
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const previews = useMemo(() => photos.map((f) => URL.createObjectURL(f)), [photos]);
  useEffect(() => () => previews.forEach(URL.revokeObjectURL), [previews]);

  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });
  const selectedStore = stores.find((s) => String(s.id) === String(form.store));
  const selectedAddress = addresses.find((a) => String(a.id) === String(form.address)) || (selectedStore && !selectedStore.team ? selectedStore.address_detail : null);
  // Ajuste heredado: el de la tienda elegida o el del perfil del vendedor
  const inheritedOnline = selectedStore ? Boolean(selectedStore.accepts_online_payment) : Boolean(user?.accepts_online_payment);

  const addPhotos = (files) => {
    const room = MAX_PHOTOS - existing.length - photos.length;
    const valid = [...files].filter((f) => f.type.startsWith("image/") && f.size <= 5 * 1024 * 1024);
    if (valid.length < files.length) toast.error("Algunas fotos se omitieron: deben ser imágenes de máximo 5 MB.");
    setPhotos([...photos, ...valid.slice(0, room)]);
  };

  const removeExisting = async (img) => {
    try {
      const part = await catalogApi.deleteImage(id, img.id);
      setExisting(part.images);
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  // Validación mínima por paso para no frenar al usuario
  const stepErrors = () => {
    const e = {};
    if (step === 0) {
      if (form.title.trim().length < 5) e.title = "Escribe qué pieza es (mínimo 5 letras).";
      if (!form.category) e.category = "Elige una categoría.";
    }
    if (step === 1 && form.year_from && form.year_to && Number(form.year_from) > Number(form.year_to))
      e.year_to = "El año final no puede ser menor al inicial.";
    if (step === 2) {
      if (!form.price || Number(form.price) < 1) e.price = "Pon un precio.";
      if (!form.address && !selectedStore?.address_detail && !selectedStore?.team) e.address = "Indica dónde está la pieza.";
    }
    return e;
  };

  const next = () => {
    const e = stepErrors();
    setErrors(e);
    if (!Object.keys(e).length) setStep(step + 1);
  };

  // Crea, cambia o quita la oferta de la pieza según lo que quedó en el formulario
  const syncOffer = async (partId) => {
    const percent = Number(offer.percent) || 0;
    const ends_at = offer.ends ? `${offer.ends}T23:59:59` : null;
    try {
      if (percent > 0 && offer.id) await offerApi.update(offer.id, { discount_percent: percent, ends_at, is_active: true });
      else if (percent > 0) await offerApi.create({ part: partId, discount_percent: percent, ends_at, title: "Oferta" });
      else if (offer.id) await offerApi.remove(offer.id);
    } catch (err) {
      toast.error(`La pieza se guardó, pero la oferta no: ${errorMessage(err)}`);
    }
  };

  const submit = async (ev) => {
    ev.preventDefault();
    if (step < STEPS.length - 1) return next();
    const e = stepErrors();
    setErrors(e);
    if (Object.keys(e).length) return;

    const values = { ...form, uploaded_images: photos };
    if (universal) Object.assign(values, { make: "", vehicle_model: "", year_from: "", year_to: "" });
    // En alta, omitimos campos vacíos; en edición se envían vacíos para poder borrarlos
    const payload = editing
      ? values
      : Object.fromEntries(Object.entries(values).filter(([, v]) => v !== "" && !(Array.isArray(v) && !v.length)));

    setSaving(true);
    try {
      const part = editing ? await catalogApi.updatePart(id, payload) : await catalogApi.createPart(payload);
      await syncOffer(part.id);
      toast.success(editing ? "Cambios guardados." : "¡Pieza publicada!");
      navigate(`/partes/${part.id}`);
    } catch (err) {
      const fe = fieldErrors(err);
      setErrors(fe);
      toast.error(errorMessage(err));
      if (fe.title || fe.category || fe.uploaded_images) setStep(0);
      else if (fe.make || fe.year_from || fe.year_to) setStep(1);
    } finally {
      setSaving(false);
    }
  };

  if (loading || !meta) return <Loader />;

  return (
    <div className="wizard">
      <div className="page-head">
        <h1>{editing ? "Editar pieza" : "Publicar una pieza"}</h1>
        {editing && <Link to={`/partes/${id}`} className="link">Ver publicación</Link>}
      </div>

      <ol className="wizard-steps">
        {STEPS.map((label, i) => (
          <li key={label} className={i === step ? "current" : i < step ? "done" : ""}>
            <button type="button" onClick={() => i < step && setStep(i)} disabled={i > step}>
              <span>{i < step ? <i className="fa-solid fa-check" aria-hidden="true" /> : i + 1}</span> {label}
            </button>
          </li>
        ))}
      </ol>

      <form onSubmit={submit} className="wizard-body" noValidate>
        {step === 0 && (
          <div className="stack">
            <Field label="¿Qué pieza es?" htmlFor="title" error={errors.title} hint="Ej. Alternador 90A, faro delantero izquierdo, marcha reconstruida">
              <input id="title" value={form.title} onChange={set("title")} maxLength={150} autoFocus />
            </Field>

            <Field label="Categoría" error={errors.category}>
              <div className="choice-grid">
                {meta.categories.map((c) => (
                  <button
                    type="button"
                    key={c.id}
                    className={`choice ${String(form.category) === String(c.id) ? "selected" : ""}`}
                    onClick={() => setForm({ ...form, category: c.id })}
                    aria-pressed={String(form.category) === String(c.id)}
                  >
                    <i className={`fa-solid ${c.icon}`} aria-hidden="true" />
                    {c.name}
                  </button>
                ))}
              </div>
            </Field>

            <Field label="Condición">
              <div className="segmented">
                {meta.conditions.map((c) => (
                  <button type="button" key={c.value} className={form.condition === c.value ? "selected" : ""} onClick={() => setForm({ ...form, condition: c.value })}>
                    {c.label}
                  </button>
                ))}
              </div>
            </Field>

            <Field label="Fotos" error={errors.uploaded_images} hint={`Hasta ${MAX_PHOTOS}. La primera será la portada. Recomendamos al menos una.`}>
              <div className="photo-grid">
                {existing.map((img) => (
                  <div key={img.id} className="photo-thumb">
                    <img src={img.image} alt="" />
                    <button type="button" onClick={() => removeExisting(img)} aria-label="Quitar foto">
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
                {existing.length + photos.length < MAX_PHOTOS && (
                  // En el celular abre la cámara directo (la galería queda en el otro botón)
                  <label className="photo-drop camera-only">
                    <i className="fa-solid fa-camera" aria-hidden="true" />
                    <span>Tomar foto</span>
                    <input type="file" accept="image/*" capture="environment" hidden onChange={(e) => addPhotos(e.target.files)} />
                  </label>
                )}
                {existing.length + photos.length < MAX_PHOTOS && (
                  <label
                    className="photo-drop"
                    onDragOver={(e) => e.preventDefault()}
                    onDrop={(e) => {
                      e.preventDefault();
                      addPhotos(e.dataTransfer.files);
                    }}
                  >
                    <i className="fa-solid fa-images" aria-hidden="true" />
                    <span>Agregar fotos</span>
                    <input type="file" accept="image/*" multiple hidden onChange={(e) => addPhotos(e.target.files)} />
                  </label>
                )}
              </div>
            </Field>
          </div>
        )}

        {step === 1 && (
          <div className="stack">
            <label className="check">
              <input type="checkbox" checked={universal} onChange={(e) => setUniversal(e.target.checked)} /> Es universal (sirve para cualquier auto)
            </label>
            {!universal && (
              <div className="grid-2">
                <Field label="Marca" htmlFor="make" error={errors.make}>
                  <select id="make" value={form.make} onChange={set("make")}>
                    <option value="">Selecciona</option>
                    {meta.makes.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field label="Modelo" htmlFor="model" hint="Ej. Tsuru, Jetta A4, Silverado">
                  <input id="model" value={form.vehicle_model} onChange={set("vehicle_model")} maxLength={60} />
                </Field>
                <Field label="Año desde" htmlFor="yf" error={errors.year_from}>
                  <select id="yf" value={form.year_from} onChange={set("year_from")}>
                    <option value="">—</option>
                    {meta.years.map((y) => (
                      <option key={y}>{y}</option>
                    ))}
                  </select>
                </Field>
                <Field label="Año hasta" htmlFor="yt" error={errors.year_to} hint="Si solo es un año, pon el mismo.">
                  <select id="yt" value={form.year_to} onChange={set("year_to")}>
                    <option value="">—</option>
                    {meta.years.map((y) => (
                      <option key={y}>{y}</option>
                    ))}
                  </select>
                </Field>
              </div>
            )}
            <details className="more-fields" open={Boolean(form.engine || form.part_number || form.position)}>
              <summary>Más datos (opcional, ayudan a que te encuentren)</summary>
              <div className="grid-2">
                <Field label="Motor" htmlFor="engine" optional>
                  <input id="engine" value={form.engine} onChange={set("engine")} placeholder="1.6L, V8 5.3L…" />
                </Field>
                <Field label="Número de parte (OEM)" htmlFor="pn" optional>
                  <input id="pn" value={form.part_number} onChange={set("part_number")} />
                </Field>
                <Field label="Posición" htmlFor="pos" optional>
                  <select id="pos" value={form.position} onChange={set("position")}>
                    {meta.positions.map((p) => (
                      <option key={p.value} value={p.value}>
                        {p.label}
                      </option>
                    ))}
                  </select>
                </Field>
              </div>
            </details>
          </div>
        )}

        {step === 2 && (
          <div className="stack">
            <div className="grid-2">
              <Field label="Precio (MXN)" htmlFor="price" error={errors.price}>
                <MoneyInput id="price" value={form.price} onValue={(price) => setForm({ ...form, price })} />
              </Field>
              <Field label="Piezas disponibles" htmlFor="stock" error={errors.stock}>
                <input id="stock" type="number" min="0" value={form.stock} onChange={set("stock")} />
              </Field>
            </div>

            <div className="offer-box">
              <Field label="Oferta" htmlFor="offer" optional hint="Sale con el precio tachado y en la sección de ofertas del inicio.">
                <select id="offer" value={offer.percent} onChange={(e) => setOffer({ ...offer, percent: e.target.value })}>
                  <option value="">Sin oferta</option>
                  {[5, 10, 15, 20, 25, 30, 40, 50].map((p) => (
                    <option key={p} value={p}>{p}% de descuento</option>
                  ))}
                </select>
              </Field>
              {offer.percent && (
                <Field label="Termina" htmlFor="offer-ends" optional hint="Vacío = hasta que la quites.">
                  <input id="offer-ends" type="date" min={new Date().toISOString().slice(0, 10)} value={offer.ends} onChange={(e) => setOffer({ ...offer, ends: e.target.value })} />
                </Field>
              )}
              {offer.percent && Number(form.price) > 0 && (
                <p className="offer-preview">
                  <s>{formatMoney(form.price)}</s> <strong>{formatMoney(Math.round(Number(form.price) * (100 - Number(offer.percent))) / 100)}</strong>
                </p>
              )}
            </div>

            <Field label="Publicar como">
              <div className="choice-list">
                <button type="button" className={`choice-row ${!form.store ? "selected" : ""}`} onClick={() => setForm({ ...form, store: "" })}>
                  <i className="fa-solid fa-user" aria-hidden="true" />
                  <span>
                    <strong>A mi nombre</strong>
                    <small>Vendedor particular</small>
                  </span>
                </button>
                {stores.map((s) => (
                  <button
                    type="button"
                    key={s.id}
                    className={`choice-row ${String(form.store) === String(s.id) ? "selected" : ""}`}
                    onClick={() => setForm({ ...form, store: s.id, address: s.team ? "" : s.address_detail?.id || form.address })}
                  >
                    <i className={`fa-solid ${s.team ? "fa-id-badge" : "fa-store"}`} aria-hidden="true" />
                    <span>
                      <strong>{s.name}</strong>
                      <small>
                        {s.team
                          ? `Como parte del equipo de @${s.owner}`
                          : s.address_detail
                            ? `${s.address_detail.city}, ${s.address_detail.state}`
                            : "Sin dirección"}
                      </small>
                    </span>
                  </button>
                ))}
                <Link to="/panel/tiendas" className="choice-row add">
                  <i className="fa-solid fa-plus" aria-hidden="true" />
                  <span>
                    <strong>Crear una tienda</strong>
                    <small>Opcional</small>
                  </span>
                </Link>
              </div>
            </Field>

            {selectedStore?.team ? (
              <p className="note-box">
                <i className="fa-solid fa-location-dot" aria-hidden="true" /> La pieza se publica a nombre de {selectedStore.name} y se ubica en la
                dirección de la tienda.
              </p>
            ) : (
            <Field label="¿Dónde está la pieza?" error={errors.address} hint="Los compradores solo ven ciudad y colonia. La dirección exacta se comparte después del pago.">
              {selectedAddress ? (
                <p className="note-box selected-address">
                  <i className="fa-solid fa-circle-check" aria-hidden="true" />
                  <span>
                    <strong>{selectedAddress.label}</strong> · {selectedAddress.full_text}
                  </span>
                </p>
              ) : (
                <p className="muted small">Elige una dirección o agrega una nueva.</p>
              )}
              {addresses.length > 0 && !newAddress && (
                <div className="choice-list">
                  {addresses.map((a) => (
                    <button type="button" key={a.id} className={`choice-row ${String(form.address) === String(a.id) ? "selected" : ""}`} onClick={() => setForm({ ...form, address: a.id })}>
                      <i className="fa-solid fa-location-dot" aria-hidden="true" />
                      <span>
                        <strong>{a.label}</strong>
                        <small>{a.full_text}</small>
                      </span>
                    </button>
                  ))}
                  <button type="button" className="choice-row add" onClick={() => setNewAddress(true)}>
                    <i className="fa-solid fa-plus" aria-hidden="true" />
                    <span>
                      <strong>Otra dirección</strong>
                    </span>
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
            )}

            {protectedPayment && (
            <Field label="¿Cómo te pueden pagar esta pieza?">
              <div className="choice-list payment-choice">
                {PAYMENT_OPTIONS.map(([value, label, help, icon]) => (
                  <button
                    type="button"
                    key={value || "auto"}
                    className={`choice-row ${form.accepts_online_payment === value ? "selected" : ""}`}
                    onClick={() => setForm({ ...form, accepts_online_payment: value })}
                    aria-pressed={form.accepts_online_payment === value}
                  >
                    <i className={`fa-solid ${icon}`} aria-hidden="true" />
                    <span>
                      <strong>{label}</strong>
                      <small>
                        {value === "" ? `${help} Hoy: ${inheritedOnline ? "acepta pago en línea" : "solo pago por fuera"}.` : help}
                      </small>
                    </span>
                  </button>
                ))}
              </div>
            </Field>
            )}

            <Field label="Descripción" htmlFor="desc" optional hint="Estado, detalles, si incluye arnés o tornillería, garantía…">
              <textarea id="desc" rows={4} value={form.description} onChange={set("description")} />
            </Field>

            {form.price && (
              <p className="muted">
                Así se verá el precio: <strong>{formatMoney(form.price)}</strong>
              </p>
            )}
          </div>
        )}

        <div className="wizard-nav">
          {step > 0 ? (
            <button type="button" className="btn btn-ghost" onClick={() => setStep(step - 1)}>
              <i className="fa-solid fa-chevron-left" aria-hidden="true" /> Atrás
            </button>
          ) : (
            <span />
          )}
          {step < STEPS.length - 1 ? (
            <button type="submit" className="btn btn-dark">
              Siguiente <i className="fa-solid fa-chevron-right" aria-hidden="true" />
            </button>
          ) : (
            <button type="submit" className="btn btn-accent btn-lg" disabled={saving}>
              {saving ? "Guardando…" : editing ? "Guardar cambios" : "Publicar pieza"}
            </button>
          )}
        </div>
      </form>
    </div>
  );
}
