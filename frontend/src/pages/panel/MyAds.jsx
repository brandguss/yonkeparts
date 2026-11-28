/** Mis anuncios: estado, semanas, resultados y corrección de anuncios rechazados. */
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { adApi } from "../../api/services";
import { EmptyState, Field, Loader, Modal } from "../../components/common";
import { BannerPreview, SponsoredCard } from "../../components/ads";
import { useToast } from "../../context/ToastContext";
import { formatMoney } from "../../utils/format";

const STATUS_CLASS = { en_revision: "pending", aprobado: "ok", rechazado: "bad", cancelado: "", finalizado: "" };

function FixModal({ campaign, onClose, onSaved }) {
  const toast = useToast();
  const [form, setForm] = useState({ title: campaign.title, subtitle: campaign.subtitle, cta_text: campaign.cta_text });
  const [image, setImage] = useState(null);
  const [busy, setBusy] = useState(false);

  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await adApi.update(campaign.id, { ...form, image });
      toast.success("Enviado a revisión otra vez.");
      onSaved();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open onClose={onClose} title="Corregir anuncio">
      <form className="stack" onSubmit={save}>
        {campaign.reject_reason && (
          <p className="note-box warn">
            <i className="fa-solid fa-circle-exclamation" aria-hidden="true" /> <span><strong>Motivo:</strong> {campaign.reject_reason}</span>
          </p>
        )}
        <Field label={`Nueva imagen (${campaign.format.min_width} × ${campaign.format.min_height} px o más)`} htmlFor="fx-img" optional>
          <input id="fx-img" type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setImage(e.target.files[0])} />
        </Field>
        <Field label="Título" htmlFor="fx-title">
          <input id="fx-title" maxLength={60} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
        </Field>
        <Field label="Subtítulo" htmlFor="fx-sub" optional>
          <input id="fx-sub" maxLength={120} value={form.subtitle} onChange={(e) => setForm({ ...form, subtitle: e.target.value })} />
        </Field>
        <Field label="Texto del botón" htmlFor="fx-cta">
          <input id="fx-cta" maxLength={24} value={form.cta_text} onChange={(e) => setForm({ ...form, cta_text: e.target.value })} />
        </Field>
        <div className="row-end">
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancelar</button>
          <button className="btn btn-accent" disabled={busy}>{busy ? "Enviando…" : "Enviar a revisión"}</button>
        </div>
      </form>
    </Modal>
  );
}

export default function MyAds() {
  const toast = useToast();
  const [ads, setAds] = useState(null);
  const [fixing, setFixing] = useState(null);

  const load = () => adApi.mine().then(setAds);
  useEffect(() => {
    load();
  }, []);

  const cancel = async (c) => {
    if (!window.confirm(`¿Cancelar «${c.title}»? Te devolvemos ${formatMoney(c.amount)} completos.`)) return;
    try {
      await adApi.cancel(c.id);
      toast.success("Anuncio cancelado. Te reembolsamos el pago.");
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Mis anuncios</h1>
          <p className="muted">Publicidad en el inicio de YonkeParts, por semana y por ciudad.</p>
        </div>
        <Link to="/panel/anunciarme" className="btn btn-accent">
          <i className="fa-solid fa-bullhorn" aria-hidden="true" /> Nuevo anuncio
        </Link>
      </div>

      {!ads ? (
        <Loader />
      ) : ads.length === 0 ? (
        <EmptyState icon="fa-bullhorn" title="Aún no te anuncias" action={<Link to="/panel/anunciarme" className="btn btn-dark">Crear mi primer anuncio</Link>}>
          Sal en el carrusel o en los cuadros del inicio para la gente de tu ciudad. Pagas por semana y el precio depende de las visitas de tu ciudad: mientras crece, cuesta menos.
        </EmptyState>
      ) : (
        <div className="stack">
          {ads.map((c) => {
            const preview = { ...c, advertiser: c.advertiser };
            return (
              <article key={c.id} className="card my-ad">
                <div className="my-ad-preview">
                  {c.format.code === "banner" ? <BannerPreview ad={preview} mobile /> : <SponsoredCard ad={preview} preview />}
                </div>
                <div className="stack my-ad-info">
                  <div className="row-between">
                    <strong>{c.format.name} · {c.city.city}</strong>
                    <span className={`buyer-chip ${STATUS_CLASS[c.status]}`}>{c.status_label}</span>
                  </div>
                  <p className="muted small">
                    Semanas: {c.weeks.map((w) => w.label).join(", ")} · Lleva a: {c.target_label} · Pagaste {formatMoney(c.amount)}
                  </p>
                  {c.status === "rechazado" && c.reject_reason && (
                    <p className="note-box warn">
                      <i className="fa-solid fa-circle-exclamation" aria-hidden="true" /> <span><strong>Corrige:</strong> {c.reject_reason}</span>
                    </p>
                  )}
                  {c.report && (
                    <dl className="work-metrics">
                      <div><dt>Vistas</dt><dd>{c.report.impressions}</dd></div>
                      <div><dt>Clics</dt><dd>{c.report.clicks} <small className="muted">({c.report.ctr}%)</small></dd></div>
                      <div><dt>Contactos</dt><dd>{c.report.contacts}</dd></div>
                    </dl>
                  )}
                  {c.refunded_at && <p className="muted small">Reembolsado.</p>}
                  {c.can_edit && (
                    <div className="row wrap">
                      <button className="btn btn-dark btn-sm" onClick={() => setFixing(c)}>
                        <i className="fa-solid fa-pen" aria-hidden="true" /> {c.status === "rechazado" ? "Corregir y reenviar" : "Editar"}
                      </button>
                      <button className="btn btn-ghost btn-sm danger" onClick={() => cancel(c)}>Cancelar y reembolsar</button>
                    </div>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
      {fixing && (
        <FixModal
          campaign={fixing}
          onClose={() => setFixing(null)}
          onSaved={() => {
            setFixing(null);
            load();
          }}
        />
      )}
    </div>
  );
}
