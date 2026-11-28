/** Admin: bandeja de anuncios por revisar (aprobar/rechazar con motivo) y calendario de ocupación. */
import { useEffect, useState } from "react";
import { errorMessage } from "../../api/client";
import { adApi } from "../../api/services";
import { BannerPreview, SponsoredCard } from "../../components/ads";
import { EmptyState, Field, Loader, Modal } from "../../components/common";
import { useToast } from "../../context/ToastContext";
import { formatDate, formatMoney } from "../../utils/format";

// Motivos frecuentes para rechazar más rápido (se pueden editar antes de enviar)
const REASONS = [
  "La imagen trae teléfono o WhatsApp; usa el botón del anuncio.",
  "La imagen está borrosa o se corta el contenido importante.",
  "El precio o la oferta del anuncio no coincide con tus publicaciones.",
  "Usa logos de marcas que sugieren que eres distribuidor oficial.",
  "El texto ocupa casi toda la imagen; deja libre el lado izquierdo.",
];

const TABS = [
  ["en_revision", "Por revisar"],
  ["aprobado", "Aprobados"],
  ["rechazado", "Rechazados"],
  ["", "Todos"],
];

const TIER_OPTIONS = [
  ["auto", "Automático (por tráfico)"],
  ["lanzamiento", "Fijar: lanzamiento"],
  ["crecimiento", "Fijar: crecimiento"],
  ["normal", "Fijar: normal"],
];

/** Nivel de precio de la ciudad: tráfico medido, umbrales y opción de fijarlo a mano. */
function CityTier({ city, thresholds, onChange }) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const p = city.pricing;
  const change = async (tier) => {
    setBusy(true);
    try {
      const updated = await adApi.setTier(city.id, tier);
      onChange(updated);
      toast.success(tier === "auto" ? "El precio vuelve a calcularse por tráfico." : "Nivel de precio fijado.");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="tier-admin">
      <div>
        <strong>{p.tier_label}</strong> {p.locked && <span className="badge">Fijado a mano</span>}
        <p className="muted small">
          {p.weekly_visitors.toLocaleString("es-MX")} visitas por semana al inicio ({p.traffic_days} días con datos).
          Crecimiento desde {thresholds.crecimiento.toLocaleString("es-MX")}; normal desde {thresholds.normal.toLocaleString("es-MX")}.
        </p>
        <p className="small">
          Hoy: banner {formatMoney(p.prices.banner)} · cuadro {formatMoney(p.prices.cuadro)} por semana.
          {p.pending && <> Sube a {p.pending.label.toLowerCase()} el {formatDate(p.pending.from)} (ya se avisó a los anunciantes).</>}
        </p>
      </div>
      <select className="auto-width" value={p.locked ? p.tier : "auto"} disabled={busy} onChange={(e) => change(e.target.value)} aria-label="Nivel de precio">
        {TIER_OPTIONS.map(([v, label]) => (
          <option key={v} value={v}>{label}</option>
        ))}
      </select>
    </div>
  );
}

function Calendar() {
  const [data, setData] = useState(null);
  const [city, setCity] = useState("");
  useEffect(() => {
    adApi.calendar(city || undefined).then(setData);
  }, [city]);
  if (!data) return <Loader />;
  if (!data.cities.length) return <EmptyState icon="fa-city" title="No hay ciudades configuradas" />;
  const current = data.cities.find((c) => c.id === data.city);
  const replaceCity = (updated) => setData((d) => ({ ...d, cities: d.cities.map((c) => (c.id === updated.id ? updated : c)) }));
  return (
    <section className="card stack">
      <div className="row-between">
        <h2>Ocupación por semana</h2>
        <select className="auto-width" value={data.city} onChange={(e) => setCity(e.target.value)} aria-label="Ciudad">
          {data.cities.map((c) => (
            <option key={c.id} value={c.id}>{c.city}, {c.state}</option>
          ))}
        </select>
      </div>
      {current && <CityTier city={current} thresholds={data.thresholds} onChange={replaceCity} />}
      <div className="table-wrap">
        <table className="table ad-calendar">
          <thead>
            <tr>
              <th>Formato</th>
              {data.calendar[0]?.weeks.map((w) => (
                <th key={w.week_start} className={w.current ? "current" : ""}>{w.current ? "Esta semana" : w.label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.calendar.map((f) => (
              <tr key={f.code}>
                <th>{f.format}</th>
                {f.weeks.map((w) => (
                  <td key={w.week_start} className={w.taken >= f.capacity ? "full" : w.taken ? "some" : ""}>
                    {w.taken}/{f.capacity}
                    {w.approved < w.taken && <small> ({w.taken - w.approved} pend.)</small>}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default function AdminAds() {
  const toast = useToast();
  const [tab, setTab] = useState("en_revision");
  const [data, setData] = useState(null);
  const [rejecting, setRejecting] = useState(null);
  const [reason, setReason] = useState("");

  const load = () => adApi.review({ status: tab || undefined }).then(setData);
  useEffect(() => {
    setData(null);
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab]);

  const decide = async (c, approve, why = "") => {
    try {
      await adApi.decide(c.id, approve, why);
      toast.success(approve ? "Anuncio aprobado." : "Rechazado. Le avisamos al vendedor.");
      setRejecting(null);
      setReason("");
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  return (
    <div className="stack">
      <div>
        <h1>Anuncios de vendedores</h1>
        <p className="muted">Revisa que cumplan los lineamientos. Lo que no se apruebe antes de su semana se reembolsa solo.</p>
      </div>
      <div className="tabs">
        {TABS.map(([value, label]) => (
          <button key={value} className={tab === value ? "active" : ""} onClick={() => setTab(value)}>
            {label}
            {value === "en_revision" && data?.pending > 0 && <span className="tab-count">{data.pending}</span>}
          </button>
        ))}
      </div>

      {!data ? (
        <Loader />
      ) : data.results.length === 0 ? (
        <EmptyState icon="fa-mug-hot" title={tab === "en_revision" ? "No hay anuncios por revisar" : "No hay anuncios aquí"} />
      ) : (
        data.results.map((c) => (
          <article key={c.id} className="card my-ad">
            <div className="my-ad-preview">
              {c.format.code === "banner" ? <BannerPreview ad={c} /> : <SponsoredCard ad={c} preview />}
            </div>
            <div className="stack my-ad-info">
              <div className="row-between">
                <strong>{c.advertiser} <small className="muted">@{c.seller_username}</small></strong>
                <span className="muted small">{formatDate(c.created_at)}</span>
              </div>
              <p className="small">
                {c.format.name} · {c.city.city} · {c.weeks.map((w) => w.label).join(", ")} · {formatMoney(c.amount)}
              </p>
              <p className="small">
                Lleva a: <a href={c.link_url} target="_blank" rel="noreferrer" className="link">{c.target_label} ({c.link_url})</a>
              </p>
              {c.reject_reason && <p className="note-box warn small">{c.reject_reason}</p>}
              {c.report && <p className="muted small">{c.report.impressions} vistas · {c.report.clicks} clics · {c.report.contacts} contactos</p>}
              {c.status === "en_revision" && (
                <div className="row wrap">
                  <button className="btn btn-accent btn-sm" onClick={() => decide(c, true)}>
                    <i className="fa-solid fa-check" aria-hidden="true" /> Aprobar
                  </button>
                  <button className="btn btn-ghost btn-sm danger" onClick={() => setRejecting(c)}>
                    Rechazar con motivo
                  </button>
                </div>
              )}
            </div>
          </article>
        ))
      )}

      <Calendar />

      <Modal open={Boolean(rejecting)} onClose={() => setRejecting(null)} title="Motivo del rechazo">
        {rejecting && (
          <div className="stack">
            <p className="muted small">El vendedor lo verá y podrá corregirlo. Elige uno o escribe el tuyo.</p>
            <div className="reason-chips">
              {REASONS.map((r) => (
                <button key={r} type="button" className={`vp-chip ${reason === r ? "active" : ""}`} onClick={() => setReason(r)}>
                  {r}
                </button>
              ))}
            </div>
            <Field label="Motivo" htmlFor="rj-reason">
              <textarea id="rj-reason" rows={3} maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} />
            </Field>
            <div className="row-end">
              <button className="btn btn-ghost" onClick={() => setRejecting(null)}>Cancelar</button>
              <button className="btn btn-danger" disabled={!reason.trim()} onClick={() => decide(rejecting, false, reason)}>
                Rechazar
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
