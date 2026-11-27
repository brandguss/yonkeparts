import { useEffect, useState } from "react";
import { errorMessage, fieldErrors } from "../../api/client";
import { catalogApi, offerApi } from "../../api/services";
import { EmptyState, Field, Loader, Modal, StatusBadge } from "../../components/common";
import { useToast } from "../../context/ToastContext";
import { formatDate, formatMoney } from "../../utils/format";

/** Ofertas del vendedor. Con `admin`, gestiona todas y puede destacarlas en el home. */
export default function MyOffers({ admin = false }) {
  const toast = useToast();
  const [offers, setOffers] = useState(null);
  const [open, setOpen] = useState(false);
  const [parts, setParts] = useState([]);
  const [partQuery, setPartQuery] = useState("");
  const [form, setForm] = useState({ part: "", discount_percent: 10, title: "", ends_at: "", is_featured: admin });
  const [errors, setErrors] = useState({});

  const load = () => offerApi.list({ page_size: 50 }).then((d) => setOffers(d.results));
  useEffect(() => {
    load();
  }, []);

  // Admin busca en todo el catálogo; el vendedor en sus piezas
  useEffect(() => {
    if (!open) return;
    const fetcher = admin ? catalogApi.parts : catalogApi.myParts;
    fetcher({ q: partQuery || undefined, page_size: 20, status: admin ? undefined : "activa" }).then((d) => setParts(d.results));
  }, [open, partQuery, admin]);

  const save = async (e) => {
    e.preventDefault();
    setErrors({});
    try {
      await offerApi.create({ ...form, ends_at: form.ends_at ? new Date(form.ends_at).toISOString() : null });
      toast.success("Oferta creada.");
      setOpen(false);
      load();
    } catch (err) {
      setErrors(fieldErrors(err));
      toast.error(errorMessage(err));
    }
  };

  const toggle = async (offer, field) => {
    try {
      await offerApi.update(offer.id, { [field]: !offer[field] });
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  const remove = async (offer) => {
    if (!window.confirm("¿Eliminar esta oferta?")) return;
    await offerApi.remove(offer.id);
    load();
  };

  if (!offers) return <Loader />;

  return (
    <div className="stack">
      <div className="page-head">
        <h1>{admin ? "Ofertas y destacados" : "Mis ofertas"}</h1>
        <button className="btn btn-accent" onClick={() => setOpen(true)}>
          <i className="fa-solid fa-tag" aria-hidden="true" /> Nueva oferta
        </button>
      </div>
      {admin && <p className="muted">Las ofertas destacadas aparecen al inicio del home. Puedes destacar ofertas de cualquier vendedor o de la tienda oficial.</p>}

      {offers.length === 0 ? (
        <EmptyState icon="fa-tags" title="No hay ofertas">Crea un descuento para mover piezas más rápido.</EmptyState>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Pieza</th>
                <th>Descuento</th>
                <th>Vigencia</th>
                <th>Estado</th>
                {admin && <th>En home</th>}
                <th aria-label="Acciones" />
              </tr>
            </thead>
            <tbody>
              {offers.map((o) => (
                <tr key={o.id}>
                  <td>
                    {o.part_title}
                    <small className="muted">{admin && `${o.seller_username} · `}{formatMoney(o.part_price)}</small>
                  </td>
                  <td>
                    -{o.discount_percent}% {o.title && <small className="muted">{o.title}</small>}
                  </td>
                  <td>{o.ends_at ? `Hasta ${formatDate(o.ends_at)}` : "Sin fecha de fin"}</td>
                  <td>
                    <button className="link-btn" onClick={() => toggle(o, "is_active")}>
                      <StatusBadge status={o.is_current ? "activa" : "pausada"} label={o.is_current ? "Vigente" : "Inactiva"} />
                    </button>
                  </td>
                  {admin && (
                    <td>
                      <label className="switch">
                        <input type="checkbox" checked={o.is_featured} onChange={() => toggle(o, "is_featured")} />
                        <span aria-hidden="true" />
                        <span className="sr-only">Destacar en home</span>
                      </label>
                    </td>
                  )}
                  <td>
                    <button className="icon-btn danger" onClick={() => remove(o)} aria-label="Eliminar">
                      <i className="fa-regular fa-trash-can" aria-hidden="true" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={open} onClose={() => setOpen(false)} title="Nueva oferta">
        <form onSubmit={save} className="stack">
          <Field label="Pieza" htmlFor="o-q" error={errors.part}>
            <input id="o-q" placeholder="Buscar pieza…" value={partQuery} onChange={(e) => setPartQuery(e.target.value)} />
            <select value={form.part} onChange={(e) => setForm({ ...form, part: e.target.value })} size={5} aria-label="Selecciona la pieza">
              {parts.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title} — {formatMoney(p.price)}
                </option>
              ))}
            </select>
          </Field>
          <div className="grid-2">
            <Field label="Descuento (%)" htmlFor="o-d" error={errors.discount_percent}>
              <input id="o-d" type="number" min={1} max={90} value={form.discount_percent} onChange={(e) => setForm({ ...form, discount_percent: e.target.value })} />
            </Field>
            <Field label="Termina" htmlFor="o-end" optional error={errors.ends_at}>
              <input id="o-end" type="datetime-local" value={form.ends_at} onChange={(e) => setForm({ ...form, ends_at: e.target.value })} />
            </Field>
          </div>
          <Field label="Etiqueta" htmlFor="o-t" optional hint="Ej. Buen Fin, Liquidación">
            <input id="o-t" maxLength={60} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </Field>
          {admin && (
            <label className="check">
              <input type="checkbox" checked={form.is_featured} onChange={(e) => setForm({ ...form, is_featured: e.target.checked })} /> Destacar en el home
            </label>
          )}
          <div className="row-end">
            <button type="button" className="btn btn-ghost" onClick={() => setOpen(false)}>
              Cancelar
            </button>
            <button className="btn btn-dark" disabled={!form.part}>
              Crear oferta
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
