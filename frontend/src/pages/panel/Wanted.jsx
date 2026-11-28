/**
 * «Busco una pieza» (comprador): pedir una pieza que no encontró, ver quién la tiene y a qué precio,
 * contactar por WhatsApp o llamada y elegir una respuesta.
 */
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { addressApi, wantedApi } from "../../api/services";
import ContactButtons from "../../components/ContactButtons";
import { EmptyState, Field, Loader, StatusBadge, VerifiedBadge } from "../../components/common";
import { useToast } from "../../context/ToastContext";
import { formatDate, formatMoney, timeAgo } from "../../utils/format";
import useMeta from "../../utils/useMeta";

/** Ciudad inicial: la que eligió en el inicio, o su primera dirección. */
function initialZone(addresses) {
  try {
    const zone = JSON.parse(localStorage.getItem("yp_zone") || "null");
    if (zone?.city) return { state: zone.state, city: zone.city };
  } catch {
    /* sin almacenamiento */
  }
  return addresses[0] ? { state: addresses[0].state, city: addresses[0].city } : { state: "Chihuahua", city: "" };
}

function RequestForm({ onCreated, onCancel, initialTitle }) {
  const meta = useMeta();
  const toast = useToast();
  const [form, setForm] = useState({ title: initialTitle || "", make: "", vehicle_model: "", year: "", category: "", details: "", state: "", city: "" });
  const [image, setImage] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  useEffect(() => {
    addressApi.list().then((list) => setForm((f) => ({ ...f, ...initialZone(list) }))).catch(() => setForm((f) => ({ ...f, ...initialZone([]) })));
  }, []);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const created = await wantedApi.create({ ...form, image });
      toast.success(
        created.notified_sellers
          ? `Listo. Avisamos a ${created.notified_sellers} vendedor(es) de tu zona.`
          : "Listo. La verán los yonkes de tu estado.",
        "complete"
      );
      onCreated(created);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (!meta) return <Loader />;
  return (
    <form className="card stack" onSubmit={submit}>
      <h2>¿Qué pieza buscas?</h2>
      <p className="muted small">Les avisamos a los yonkes y tiendas de tu zona. Tu teléfono no se comparte: tú decides a quién escribirle.</p>
      <Field label="Pieza" htmlFor="w-title" hint="Ej. «Faro izquierdo», «Marcha», «Puerta trasera derecha».">
        <input id="w-title" value={form.title} onChange={set("title")} maxLength={120} required autoFocus />
      </Field>
      <div className="grid-3">
        <Field label="Marca" htmlFor="w-make" optional>
          <select id="w-make" value={form.make} onChange={set("make")}>
            <option value="">Cualquiera</option>
            {meta.makes.map((m) => (
              <option key={m.id} value={m.id}>{m.name}</option>
            ))}
          </select>
        </Field>
        <Field label="Modelo" htmlFor="w-model" optional>
          <input id="w-model" value={form.vehicle_model} onChange={set("vehicle_model")} placeholder="Tsuru, Jetta…" maxLength={60} />
        </Field>
        <Field label="Año" htmlFor="w-year" optional>
          <input id="w-year" type="number" min="1950" max={new Date().getFullYear() + 1} value={form.year} onChange={set("year")} />
        </Field>
      </div>
      <Field label="Detalles" htmlFor="w-details" optional hint="Lado, motor, color, número de parte… Mientras más claro, mejores respuestas.">
        <textarea id="w-details" rows={3} value={form.details} onChange={set("details")} maxLength={500} />
      </Field>
      <div className="grid-2">
        <Field label="Estado" htmlFor="w-state">
          <select id="w-state" value={form.state} onChange={set("state")} required>
            <option value="">Elige</option>
            {meta.states.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
        </Field>
        <Field label="Ciudad" htmlFor="w-city">
          <input id="w-city" value={form.city} onChange={set("city")} required />
        </Field>
      </div>
      <Field label="Foto de la pieza o del carro" htmlFor="w-image" optional>
        <input id="w-image" type="file" accept="image/*" onChange={(e) => setImage(e.target.files[0] || null)} />
      </Field>
      <div className="row-end">
        {onCancel && <button type="button" className="btn btn-ghost" onClick={onCancel}>Cancelar</button>}
        <button className="btn btn-accent" disabled={busy}>{busy ? "Enviando…" : "Pedir a los yonkes"}</button>
      </div>
    </form>
  );
}

function RequestCard({ r }) {
  return (
    <Link to={`/panel/busco/${r.id}`} className="card wanted-card">
      <div>
        <strong>{r.title}</strong>
        {r.vehicle_label && <span className="muted"> · {r.vehicle_label}</span>}
        <small className="muted">{r.city} · {timeAgo(r.created_at)}</small>
      </div>
      <div className="wanted-count">
        <strong>{r.responses_count}</strong>
        <small>{r.responses_count === 1 ? "respuesta" : "respuestas"}</small>
      </div>
      <StatusBadge status={r.status} label={r.status_label} />
    </Link>
  );
}

export default function Wanted() {
  const [params, setParams] = useSearchParams();
  const [list, setList] = useState(null);
  const creating = params.get("nueva") !== null;
  const navigate = useNavigate();

  useEffect(() => {
    wantedApi.mine().then(setList);
  }, []);

  if (!list) return <Loader />;
  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Busco una pieza</h1>
          <p className="muted">¿No la encontraste publicada? Pídela y los yonkes de tu zona te dicen si la tienen y a qué precio.</p>
        </div>
        {!creating && (
          <button type="button" className="btn btn-accent" onClick={() => setParams({ nueva: "" })}>
            <i className="fa-solid fa-plus" aria-hidden="true" /> Pedir una pieza
          </button>
        )}
      </div>
      {creating && (
        <RequestForm
          initialTitle={params.get("q") || ""}
          onCancel={list.length ? () => setParams({}) : null}
          onCreated={(r) => navigate(`/panel/busco/${r.id}`)}
        />
      )}
      {!creating && !list.length && (
        <EmptyState icon="fa-magnifying-glass" title="Todavía no has pedido piezas" action={<button className="btn btn-accent" onClick={() => setParams({ nueva: "" })}>Pedir una pieza</button>}>
          Funciona como los grupos de WhatsApp de yonkes, pero ordenado: te llegan las respuestas con precio en un solo lugar.
        </EmptyState>
      )}
      <div className="stack">
        {list.map((r) => (
          <RequestCard key={r.id} r={r} />
        ))}
      </div>
    </div>
  );
}

export function WantedDetail() {
  const { id } = useParams();
  const toast = useToast();
  const [data, setData] = useState(null);

  useEffect(() => {
    wantedApi.get(id).then(setData).catch((err) => toast.error(errorMessage(err)));
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  const act = async (fn, message) => {
    try {
      setData(await fn());
      toast.success(message, "complete");
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  if (!data) return <Loader />;
  return (
    <div className="stack">
      <Link to="/panel/busco" className="link"><i className="fa-solid fa-chevron-left" aria-hidden="true" /> Mis solicitudes</Link>
      <div className="card wanted-head">
        {data.image && <img src={data.image} alt="" />}
        <div>
          <h1>{data.title}</h1>
          <p className="muted">
            {[data.vehicle_label, data.category_name, `${data.city}, ${data.state}`].filter(Boolean).join(" · ")}
          </p>
          {data.details && <p>{data.details}</p>}
          <p className="small muted">
            <StatusBadge status={data.status} label={data.status_label} />{" "}
            {data.is_open && `Avisamos a ${data.notified_sellers} vendedor(es). Sigue abierta hasta el ${formatDate(data.expires_at)}.`}
          </p>
        </div>
        {data.is_open && (
          <div className="wanted-head-actions">
            <button type="button" className="btn btn-light btn-sm" onClick={() => act(() => wantedApi.close(data.id, true), "¡Qué bien! Cerramos tu solicitud.")}>
              Ya la conseguí
            </button>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => act(() => wantedApi.close(data.id, false), "Solicitud cerrada.")}>
              Ya no la busco
            </button>
          </div>
        )}
      </div>

      <h2>Respuestas ({data.responses.length})</h2>
      {!data.responses.length && (
        <EmptyState icon="fa-hourglass-half" title="Esperando respuestas">
          Te avisamos en cuanto un yonke te diga que la tiene. Normalmente llegan en las primeras horas.
        </EmptyState>
      )}
      <div className="stack">
        {data.responses.map((r) => (
          <article key={r.id} className={`card response-card ${r.is_chosen ? "chosen" : ""}`}>
            <div className="response-main">
              <strong className="response-price">{formatMoney(r.price)}</strong>
              <span className="badge">{r.condition_label}</span>
              <p>
                {r.store_slug ? <Link to={`/tiendas/${r.store_slug}`}>{r.seller_name}</Link> : r.seller_name}{" "}
                {r.is_verified && <VerifiedBadge />} <small className="muted">· {timeAgo(r.created_at)}</small>
              </p>
              {r.message && <p className="response-message">«{r.message}»</p>}
              {r.part && <Link to={`/partes/${r.part}`} className="link small">Ver su publicación: {r.part_title}</Link>}
            </div>
            <div className="response-actions">
              <ContactButtons target={r.store_slug ? { store: r.store_slug } : {}} whatsapp={r.whatsapp_link} phone={r.phone} layout="column" />
              {r.is_chosen ? (
                <span className="badge badge-teal"><i className="fa-solid fa-check" aria-hidden="true" /> La elegiste</span>
              ) : (
                data.is_open && (
                  <button type="button" className="btn btn-light btn-sm" onClick={() => act(() => wantedApi.choose(data.id, r.id), "Le avisamos al vendedor.")}>
                    Me quedo con esta
                  </button>
                )
              )}
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
