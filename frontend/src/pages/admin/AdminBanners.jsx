import { useEffect, useState } from "react";
import { errorMessage, fieldErrors } from "../../api/client";
import { panelApi } from "../../api/services";
import { EmptyState, Field, Loader, Modal } from "../../components/common";
import { useToast } from "../../context/ToastContext";
import { formatDate } from "../../utils/format";

const EMPTY = { title: "", subtitle: "", cta_text: "Ver ofertas", link_url: "/buscar?on_offer=true", order: 0, is_active: true, starts_at: "", ends_at: "", image: null, advertiser: "", state: "", city: "" };
const toLocal = (iso) => (iso ? new Date(iso).toISOString().slice(0, 16) : "");

/** Banners del home: el primero activo es el hero principal; los demás salen como promociones. */
export default function AdminBanners() {
  const toast = useToast();
  const [list, setList] = useState(null);
  const [editing, setEditing] = useState(undefined);
  const [form, setForm] = useState(EMPTY);
  const [errors, setErrors] = useState({});

  const load = () => panelApi.banners().then(setList);
  useEffect(() => {
    load();
  }, []);

  const openForm = (banner) => {
    setEditing(banner);
    setErrors({});
    setForm(banner ? { ...EMPTY, ...banner, image: null, starts_at: toLocal(banner.starts_at), ends_at: toLocal(banner.ends_at) } : EMPTY);
  };

  const save = async (e) => {
    e.preventDefault();
    const payload = {
      ...form,
      starts_at: form.starts_at ? new Date(form.starts_at).toISOString() : "",
      ends_at: form.ends_at ? new Date(form.ends_at).toISOString() : "",
    };
    if (!payload.image) delete payload.image;
    delete payload.id;
    delete payload.created_at;
    try {
      if (editing) await panelApi.updateBanner(editing.id, payload);
      else await panelApi.createBanner(payload);
      toast.success("Banner guardado.");
      setEditing(undefined);
      load();
    } catch (err) {
      setErrors(fieldErrors(err));
      toast.error(errorMessage(err));
    }
  };

  const remove = async (b) => {
    if (!window.confirm(`¿Eliminar el banner «${b.title}»?`)) return;
    await panelApi.deleteBanner(b.id);
    load();
  };

  if (!list) return <Loader />;
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  return (
    <div className="stack">
      <div className="page-head">
        <h1>Banners del home</h1>
        <button className="btn btn-accent" onClick={() => openForm(null)}>
          <i className="fa-solid fa-plus" aria-hidden="true" /> Nuevo banner
        </button>
      </div>
      <p className="muted">El banner activo con menor orden se muestra como portada principal del home. Los siguientes aparecen como promociones debajo de las ofertas destacadas.</p>
      {list.length === 0 ? (
        <EmptyState icon="fa-bullhorn" title="No hay banners">Sin banners, el home muestra el mensaje por defecto.</EmptyState>
      ) : (
        <div className="banner-list">
          {list.map((b) => (
            <article key={b.id} className={`banner-item ${b.is_active ? "" : "row-muted"}`} style={b.image ? { backgroundImage: `url(${b.image})` } : undefined}>
              <div>
                <small>
                  Orden {b.order}{!b.is_active && " · Inactivo"}{b.ends_at && ` · Hasta ${formatDate(b.ends_at)}`}
                  {" · "}{b.city ? `${b.city}, ${b.state}` : b.state || "Todo el país"}
                  {b.advertiser && ` · ${b.advertiser}`}
                </small>
                <strong>{b.title}</strong>
                <span>{b.subtitle}</span>
                <small className="banner-metrics">
                  {b.impressions.toLocaleString("es-MX")} vistas · {b.clicks.toLocaleString("es-MX")} clics
                  {b.impressions > 0 && ` · ${((b.clicks * 100) / b.impressions).toFixed(1)}% de clics`}
                </small>
              </div>
              <div className="row-actions">
                <button className="icon-btn" onClick={() => openForm(b)} aria-label="Editar"><i className="fa-solid fa-pen" aria-hidden="true" /></button>
                <button className="icon-btn danger" onClick={() => remove(b)} aria-label="Eliminar"><i className="fa-regular fa-trash-can" aria-hidden="true" /></button>
              </div>
            </article>
          ))}
        </div>
      )}

      <Modal open={editing !== undefined} onClose={() => setEditing(undefined)} title={editing ? "Editar banner" : "Nuevo banner"}>
        <form onSubmit={save} className="stack">
          <Field label="Título" htmlFor="b-t" error={errors.title}>
            <input id="b-t" value={form.title} onChange={set("title")} maxLength={100} required />
          </Field>
          <Field label="Subtítulo" htmlFor="b-s" optional>
            <input id="b-s" value={form.subtitle} onChange={set("subtitle")} maxLength={200} />
          </Field>
          <div className="grid-2">
            <Field label="Texto del botón" htmlFor="b-c" optional>
              <input id="b-c" value={form.cta_text} onChange={set("cta_text")} maxLength={40} />
            </Field>
            <Field label="Enlace" htmlFor="b-l" optional hint="Ej. /tiendas/yonkeparts-oficial">
              <input id="b-l" value={form.link_url} onChange={set("link_url")} />
            </Field>
            <Field label="Inicia" htmlFor="b-i" optional>
              <input id="b-i" type="datetime-local" value={form.starts_at} onChange={set("starts_at")} />
            </Field>
            <Field label="Termina" htmlFor="b-f" optional>
              <input id="b-f" type="datetime-local" value={form.ends_at} onChange={set("ends_at")} />
            </Field>
            <Field label="Anunciante" htmlFor="b-adv" optional hint="Quién paga el banner (para tu reporte).">
              <input id="b-adv" value={form.advertiser} onChange={set("advertiser")} maxLength={120} />
            </Field>
            <Field label="Estado" htmlFor="b-st" optional hint="Vacío = todo el país.">
              <input id="b-st" value={form.state} onChange={set("state")} maxLength={60} placeholder="Chihuahua" />
            </Field>
            <Field label="Ciudad" htmlFor="b-city" optional hint="Vacío = todo el estado.">
              <input id="b-city" value={form.city} onChange={set("city")} maxLength={80} placeholder="Ciudad Juárez" />
            </Field>
            <Field label="Orden" htmlFor="b-o">
              <input id="b-o" type="number" min={0} value={form.order} onChange={set("order")} />
            </Field>
            <Field label="Imagen de fondo" htmlFor="b-img" optional hint="Horizontal, 1600 × 600 px o más. El texto va a la izquierda: deja el producto del lado derecho de la imagen.">
              <input id="b-img" type="file" accept="image/*" onChange={(e) => setForm({ ...form, image: e.target.files[0] })} />
            </Field>
          </div>
          <label className="check">
            <input type="checkbox" checked={form.is_active} onChange={set("is_active")} /> Activo
          </label>
          <div className="row-end">
            <button type="button" className="btn btn-ghost" onClick={() => setEditing(undefined)}>Cancelar</button>
            <button className="btn btn-dark">Guardar banner</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
