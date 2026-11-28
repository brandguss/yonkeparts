/**
 * Anunciarme: el vendedor compra publicidad en 4 pasos.
 * 1) Formato, ciudad y semanas (calendario con lugares libres)
 * 2) Diseño: imagen, textos y a dónde lleva (vista previa en computadora y celular)
 * 3) Lineamientos y pago
 * 4) Listo: queda en revisión
 */
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { adApi } from "../../api/services";
import CardForm from "../../components/CardForm";
import { BannerPreview, Guidelines, SponsoredCard, TrafficPriceNote } from "../../components/ads";
import { EmptyState, Field, Loader } from "../../components/common";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { formatMoney } from "../../utils/format";

const STEPS = ["Dónde y cuándo", "Diseño", "Pagar", "Listo"];

/** Empieza en la ciudad que el usuario eligió en el inicio; si no, la de más tráfico. */
function preferredCity(cities) {
  let zone = null;
  try {
    zone = JSON.parse(localStorage.getItem("yp_zone") || "null");
  } catch {
    zone = null;
  }
  // Compara sin acentos ni mayúsculas: "Ciudad Juárez" = "ciudad juarez"
  const plain = (text) => (text || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const same = (a, b) => plain(a) === plain(b);
  const byZone = zone && cities.find((c) => same(c.city, zone.city) && same(c.state, zone.state));
  return byZone || [...cities].sort((a, b) => (b.pricing?.weekly_visitors || 0) - (a.pricing?.weekly_visitors || 0))[0];
}

/** Lee el tamaño de la imagen en el navegador para avisar antes de pagar. */
function readImage(file) {
  return new Promise((resolve) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => resolve({ url, width: img.naturalWidth, height: img.naturalHeight });
    img.onerror = () => resolve({ url, width: 0, height: 0 });
    img.src = url;
  });
}

export default function Advertise() {
  const toast = useToast();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [options, setOptions] = useState(null);
  const [step, setStep] = useState(0);
  const [form, setForm] = useState({ format: "banner", city: "", weeks: [], title: "", subtitle: "", cta_text: "Ver tienda", target_type: "store", target_id: "" });
  const [calendar, setCalendar] = useState(null);
  const [quote, setQuote] = useState(null);
  const [image, setImage] = useState(null); // { file, url, width, height }
  const [mobilePreview, setMobilePreview] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [created, setCreated] = useState(null);

  useEffect(() => {
    adApi.options().then((o) => {
      setOptions(o);
      const firstTarget = ["store", "bundle", "part"].find((t) => o.targets[t].length);
      setForm((f) => ({
        ...f,
        city: preferredCity(o.cities)?.id || "",
        target_type: firstTarget || "store",
        target_id: firstTarget ? o.targets[firstTarget][0].id : "",
        cta_text: firstTarget === "part" ? "Ver pieza" : firstTarget === "bundle" ? "Ver paquete" : "Ver tienda",
      }));
    });
  }, []);

  // Calendario del formato y ciudad elegidos
  useEffect(() => {
    if (!form.city) return;
    setCalendar(null);
    adApi.availability(form.format, form.city).then(setCalendar);
    setForm((f) => ({ ...f, weeks: [] }));
  }, [form.format, form.city]);

  // Precio en vivo
  useEffect(() => {
    if (!form.weeks.length) return setQuote(null);
    adApi.quote(form.format, form.weeks, form.city).then(setQuote).catch(() => setQuote(null));
  }, [form.format, form.weeks, form.city]);

  const fmt = options?.formats.find((f) => f.code === form.format);
  // Precio por tráfico de la ciudad elegida (lanzamiento, crecimiento o normal)
  const cityPricing = options?.cities.find((c) => String(c.id) === String(form.city))?.pricing;
  const targets = options?.targets[form.target_type] || [];
  const advertiser = useMemo(() => {
    if (form.target_type === "store") return targets.find((t) => String(t.id) === String(form.target_id))?.label || user?.username;
    return options?.targets.store[0]?.label || user?.username;
  }, [form.target_type, form.target_id, targets, options, user]);
  const imageOk = image && fmt && image.width >= fmt.min_width && image.height >= fmt.min_height && image.file.size <= 3 * 1024 * 1024;

  if (!options) return <Loader />;
  if (!options.cities.length) return <EmptyState icon="fa-bullhorn" title="Pronto podrás anunciarte">Todavía no abrimos la venta de publicidad en ninguna ciudad.</EmptyState>;
  if (!Object.values(options.targets).some((t) => t.length))
    return (
      <EmptyState icon="fa-bullhorn" title="Primero publica algo para anunciar" action={<Link to="/panel/publicar" className="btn btn-accent">Publicar pieza</Link>}>
        El anuncio lleva a tu tienda, a una pieza o a un paquete tuyo.
      </EmptyState>
    );

  const toggleWeek = (w) =>
    setForm((f) => ({ ...f, weeks: f.weeks.includes(w) ? f.weeks.filter((x) => x !== w) : [...f.weeks, w].sort() }));

  const pickImage = async (file) => {
    if (!file) return;
    const info = await readImage(file);
    setImage({ file, ...info });
  };

  const pay = async ({ token, card_last4 }) => {
    setBusy(true);
    try {
      const campaign = await adApi.create({
        ...form, token, card_last4, image: image.file, accept_guidelines: "true",
      });
      setCreated(campaign);
      setStep(3);
      toast.success("Pago aprobado. Tu anuncio está en revisión.", "payment");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const ad = { image: image?.url, title: form.title, subtitle: form.subtitle, cta_text: form.cta_text, advertiser };
  const free = Number(quote?.total) === 0;

  return (
    <div className="stack advertise">
      <div className="page-head">
        <div>
          <h1>Anúnciate en el inicio</h1>
          <p className="muted">Llega a quienes buscan piezas en tu ciudad. Pagas por semana y lo revisamos antes de publicarlo.</p>
        </div>
        <Link to="/panel/anuncios" className="link">Mis anuncios</Link>
      </div>

      <ol className="wizard-steps" aria-label="Pasos">
        {STEPS.map((label, i) => (
          <li key={label} className={i === step ? "current" : i < step ? "done" : ""}>
            <span>{i < step ? <i className="fa-solid fa-check" aria-hidden="true" /> : i + 1}</span> {label}
          </li>
        ))}
      </ol>

      {step === 0 && (
        <section className="card stack">
          <h2>¿Qué tipo de anuncio?</h2>
          <div className="choice-list ad-format-choice">
            {options.formats.map((f) => (
              <button type="button" key={f.code} className={`choice-row ${form.format === f.code ? "selected" : ""}`} onClick={() => setForm({ ...form, format: f.code })}>
                <i className={`fa-solid ${f.code === "banner" ? "fa-panorama" : "fa-square"}`} aria-hidden="true" />
                <span>
                  <strong>
                    {f.name} · {formatMoney(cityPricing?.prices[f.code] ?? f.price_week)}/semana
                    {cityPricing && !cityPricing.is_full_price && <s className="muted price-was">{formatMoney(f.price_week)}</s>}
                  </strong>
                  <small>{f.description}</small>
                </span>
              </button>
            ))}
          </div>
          {Number(options.discount_percent) > 0 && (
            <p className="note-box">
              <i className="fa-solid fa-bolt" aria-hidden="true" /> Con tu plan {options.plan} tienes {options.discount_percent}% de descuento
              {options.plan_credit === "cuadro" && " y 1 semana de cuadro patrocinado gratis cada mes"}.
            </p>
          )}

          <Field label="Ciudad" htmlFor="ad-city" hint="Tu anuncio solo lo ve gente de esa ciudad.">
            <select id="ad-city" value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })}>
              {options.cities.map((c) => (
                <option key={c.id} value={c.id}>{c.city}, {c.state}</option>
              ))}
            </select>
          </Field>
          {cityPricing && <TrafficPriceNote pricing={cityPricing} formatCode={form.format} noticeDays={options.tier_notice_days} />}

          <div>
            <h3 className="field-title">Semanas (de lunes a domingo)</h3>
            <p className="muted small">Cada 4 semanas que compres, 1 es gratis.</p>
            {!calendar ? (
              <Loader />
            ) : (
              <div className="week-grid">
                {calendar.map((w) => {
                  const selected = form.weeks.includes(w.week_start);
                  return (
                    <button
                      key={w.week_start}
                      type="button"
                      className={`week-cell ${selected ? "selected" : ""} ${w.available ? "" : "full"}`}
                      disabled={!w.available && !selected}
                      onClick={() => toggleWeek(w.week_start)}
                      aria-pressed={selected}
                    >
                      <strong>{w.label}</strong>
                      <span className="week-slots" aria-hidden="true">
                        {Array.from({ length: w.capacity }, (_, i) => (
                          <i key={i} className={i < w.capacity - w.free ? "taken" : ""} />
                        ))}
                      </span>
                      <small>{w.available ? `Quedan ${w.free} de ${w.capacity}` : w.reason}</small>
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          <footer className="wizard-footer">
            <div className="quote-box">
              {quote ? (
                <>
                  <strong>{free ? "Gratis" : formatMoney(quote.total)}</strong>
                  <small>{quote.lines.join(" · ")}</small>
                </>
              ) : (
                <small className="muted">Elige una o más semanas para ver el precio.</small>
              )}
            </div>
            <button className="btn btn-accent" disabled={!form.weeks.length} onClick={() => setStep(1)}>
              Siguiente: diseño <i className="fa-solid fa-chevron-right" aria-hidden="true" />
            </button>
          </footer>
        </section>
      )}

      {step === 1 && (
        <section className="card stack">
          <div className="ad-design">
            <div className="stack">
              <Field
                label={`Imagen (${fmt.min_width} × ${fmt.min_height} px o más)`}
                htmlFor="ad-img"
                hint="JPG, PNG o WebP, máximo 3 MB."
                error={image && !imageOk ? `Tu imagen mide ${image.width} × ${image.height} px${image.file.size > 3 * 1024 * 1024 ? " y pesa más de 3 MB" : ""}.` : ""}
              >
                <input id="ad-img" type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => pickImage(e.target.files[0])} />
              </Field>
              <Field label="Título" htmlFor="ad-title" hint={`${form.title.length}/60`}>
                <input id="ad-title" maxLength={60} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="Todo para Tsuru y Sentra" />
              </Field>
              <Field label="Subtítulo" htmlFor="ad-sub" optional hint={`${form.subtitle.length}/120`}>
                <input id="ad-sub" maxLength={120} value={form.subtitle} onChange={(e) => setForm({ ...form, subtitle: e.target.value })} placeholder="Motores, transmisiones y suspensión con garantía" />
              </Field>
              <div className="grid-2">
                <Field label="¿A dónde lleva?" htmlFor="ad-target-type">
                  <select
                    id="ad-target-type"
                    value={form.target_type}
                    onChange={(e) => {
                      const t = e.target.value;
                      setForm({ ...form, target_type: t, target_id: options.targets[t][0]?.id || "", cta_text: t === "part" ? "Ver pieza" : t === "bundle" ? "Ver paquete" : "Ver tienda" });
                    }}
                  >
                    {options.targets.store.length > 0 && <option value="store">Mi tienda</option>}
                    {options.targets.part.length > 0 && <option value="part">Una pieza</option>}
                    {options.targets.bundle.length > 0 && <option value="bundle">Un paquete</option>}
                  </select>
                </Field>
                <Field label="Cuál" htmlFor="ad-target">
                  <select id="ad-target" value={form.target_id} onChange={(e) => setForm({ ...form, target_id: e.target.value })}>
                    {targets.map((t) => (
                      <option key={t.id} value={t.id}>{t.label}</option>
                    ))}
                  </select>
                </Field>
              </div>
              <Field label="Texto del botón" htmlFor="ad-cta">
                <input id="ad-cta" maxLength={24} value={form.cta_text} onChange={(e) => setForm({ ...form, cta_text: e.target.value })} />
              </Field>
            </div>
            <div className="stack ad-preview-col">
              <div className="row-between">
                <h3 className="field-title">Así se verá</h3>
                {form.format === "banner" && (
                  <div className="chip-toggle small" role="tablist" aria-label="Vista">
                    <button className={!mobilePreview ? "active" : ""} onClick={() => setMobilePreview(false)}>Computadora</button>
                    <button className={mobilePreview ? "active" : ""} onClick={() => setMobilePreview(true)}>Celular</button>
                  </div>
                )}
              </div>
              {form.format === "banner" ? <BannerPreview ad={ad} mobile={mobilePreview} /> : <div className="sponsored-preview"><SponsoredCard ad={ad} preview /></div>}
            </div>
          </div>
          <footer className="wizard-footer">
            <button className="btn btn-ghost" onClick={() => setStep(0)}>
              <i className="fa-solid fa-chevron-left" aria-hidden="true" /> Atrás
            </button>
            <button className="btn btn-accent" disabled={!imageOk || form.title.trim().length < 4 || !form.target_id} onClick={() => setStep(2)}>
              Siguiente: pagar <i className="fa-solid fa-chevron-right" aria-hidden="true" />
            </button>
          </footer>
        </section>
      )}

      {step === 2 && (
        <section className="card stack">
          <h2>Lineamientos de publicidad</h2>
          <Guidelines />
          <label className="check">
            <input type="checkbox" checked={accepted} onChange={(e) => setAccepted(e.target.checked)} />
            <span>
              Acepto los lineamientos y los <Link to="/terminos" className="link" target="_blank">Términos</Link>. Entiendo que el anuncio se publica cuando YonkeParts lo aprueba.
            </span>
          </label>
          <div className="pay-summary">
            <span>
              {fmt.name} · {options.cities.find((c) => String(c.id) === String(form.city))?.city} · {form.weeks.length} semana(s)
            </span>
            <strong>{free ? "Gratis" : formatMoney(quote?.total)}</strong>
          </div>
          {accepted &&
            (free ? (
              <button className="btn btn-accent btn-lg" disabled={busy} onClick={() => pay({ token: "", card_last4: "" })}>
                {busy ? "Enviando…" : "Enviar a revisión"}
              </button>
            ) : (
              <CardForm submitLabel={busy ? "Pagando…" : `Pagar ${formatMoney(quote?.total)}`} busy={busy} onSubmit={pay} compact />
            ))}
          <button className="btn btn-ghost align-start" onClick={() => setStep(1)}>
            <i className="fa-solid fa-chevron-left" aria-hidden="true" /> Atrás
          </button>
        </section>
      )}

      {step === 3 && created && (
        <section className="card stack ad-done">
          <div className="confirm-icon ok" aria-hidden="true">
            <i className="fa-solid fa-bullhorn" />
          </div>
          <h2>¡Listo! Tu anuncio está en revisión</h2>
          <p>
            Lo revisamos normalmente en menos de 24 horas. Si hay que cambiar algo te avisamos el motivo y lo corriges desde «Mis anuncios». Si no
            se aprueba antes del {created.weeks[0]?.label}, te devolvemos el pago completo.
          </p>
          <div className="row">
            <button className="btn btn-dark" onClick={() => navigate("/panel/anuncios")}>Ver mis anuncios</button>
          </div>
        </section>
      )}
    </div>
  );
}
