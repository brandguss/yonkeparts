/**
 * «Piden piezas» (vendedor): lo que buscan los compradores de su zona. Responde con precio y, si quiere,
 * con su publicación. El comprador ve las respuestas y decide a quién escribir.
 */
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { catalogApi, wantedApi } from "../../api/services";
import MoneyInput from "../../components/MoneyInput";
import { EmptyState, Field, Loader, Modal } from "../../components/common";
import { useToast } from "../../context/ToastContext";
import { formatMoney, timeAgo } from "../../utils/format";
import useMeta from "../../utils/useMeta";

function RespondModal({ request, myParts, onClose, onDone }) {
  const toast = useToast();
  const [form, setForm] = useState({ price: "", condition: "usado", message: "", part: "" });
  const [busy, setBusy] = useState(false);
  // Sugiere primero las piezas cuyo título se parece a lo que buscan
  const suggested = useMemo(() => {
    const words = request.title.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").split(/\s+/).filter((w) => w.length > 3);
    const score = (p) => words.filter((w) => p.title.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").includes(w.slice(0, -1))).length;
    return [...myParts].sort((a, b) => score(b) - score(a));
  }, [request, myParts]);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const updated = await wantedApi.respond(request.id, { ...form, part: form.part || undefined });
      toast.success("Respuesta enviada. Le avisamos al comprador.", "complete");
      onDone(updated);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open onClose={onClose} title={`Tengo: ${request.title}`}>
      <form className="stack" onSubmit={submit}>
        <div className="grid-2">
          <Field label="Tu precio" htmlFor="r-price">
            <MoneyInput id="r-price" value={form.price} onValue={(price) => setForm({ ...form, price })} required autoFocus />
          </Field>
          <Field label="Estado" htmlFor="r-cond">
            <select id="r-cond" value={form.condition} onChange={(e) => setForm({ ...form, condition: e.target.value })}>
              <option value="usado">Usado</option>
              <option value="nuevo">Nuevo</option>
              <option value="reconstruido">Reconstruido</option>
            </select>
          </Field>
        </div>
        <Field label="Mensaje" htmlFor="r-msg" optional hint="Ej. «Original, sin golpes. Te la aparto hoy».">
          <input id="r-msg" value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} maxLength={300} />
        </Field>
        {myParts.length > 0 && (
          <Field label="Liga tu publicación" htmlFor="r-part" optional hint="Así el comprador ve fotos y detalles.">
            <select id="r-part" value={form.part} onChange={(e) => setForm({ ...form, part: e.target.value })}>
              <option value="">Sin publicación</option>
              {suggested.map((p) => (
                <option key={p.id} value={p.id}>{p.title} · {formatMoney(p.price)}</option>
              ))}
            </select>
          </Field>
        )}
        <p className="muted small">El comprador verá tu precio, tu mensaje y tus botones de WhatsApp y llamada.</p>
        <div className="row-end">
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancelar</button>
          <button className="btn btn-accent" disabled={busy}>{busy ? "Enviando…" : "Enviar respuesta"}</button>
        </div>
      </form>
    </Modal>
  );
}

export default function WantedInbox() {
  const meta = useMeta();
  const [params, setParams] = useSearchParams();
  const view = params.get("vista") || "abiertas";
  const scope = params.get("zona") || "state";
  const make = params.get("marca") || "";
  const highlight = Number(params.get("ver")) || null;
  const [data, setData] = useState(null);
  const [myParts, setMyParts] = useState([]);
  const [responding, setResponding] = useState(null);

  useEffect(() => {
    catalogApi.myParts({ status: "activa", page_size: 200 }).then((r) => setMyParts(r.results || r)).catch(() => {});
  }, []);

  useEffect(() => {
    setData(null);
    wantedApi.inbox({ vista: view, scope, make: make || undefined }).then((d) => {
      setData(d);
      // Llegó desde una notificación: abre directo para responder
      const target = highlight && d.results.find((r) => r.id === highlight && !r.my_response);
      if (target) setResponding(target);
    });
  }, [view, scope, make]); // eslint-disable-line react-hooks/exhaustive-deps

  const update = (key, value) => {
    const next = new URLSearchParams(params);
    next.delete("ver");
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  };

  return (
    <div className="stack">
      <div>
        <h1>Piden piezas</h1>
        <p className="muted">Compradores de tu zona que no encontraron una pieza. Si la tienes, respóndeles con tu precio.</p>
      </div>

      <div className="board-filters">
        <div className="tabs" role="tablist">
          {[["abiertas", "Por responder", "fa-inbox"], ["respondidas", "Respondidas", "fa-reply"]].map(([key, label, icon]) => (
            <button key={key} type="button" role="tab" aria-selected={view === key} className={view === key ? "active" : ""} onClick={() => update("vista", key === "abiertas" ? "" : key)}>
              <i className={`fa-solid ${icon}`} aria-hidden="true" /> {label}
            </button>
          ))}
        </div>
        {view === "abiertas" && (
          <>
            <select aria-label="Zona" value={scope} onChange={(e) => update("zona", e.target.value === "state" ? "" : e.target.value)}>
              <option value="state">Todo mi estado</option>
              <option value="city">Solo mi ciudad</option>
            </select>
            {meta && (
              <select aria-label="Marca" value={make} onChange={(e) => update("marca", e.target.value)}>
                <option value="">Todas las marcas</option>
                {meta.makes.map((m) => (
                  <option key={m.slug} value={m.slug}>{m.name}</option>
                ))}
              </select>
            )}
          </>
        )}
      </div>

      {data && data.responses_left !== null && (
        <p className="note-box small">
          <i className="fa-solid fa-bolt" aria-hidden="true" /> Te quedan {data.responses_left} de {data.free_limit} respuestas este mes con el plan Gratis.{" "}
          <Link to="/panel/plan">Con Pro respondes sin límite</Link>.
        </p>
      )}

      {!data ? (
        <Loader />
      ) : !data.results.length ? (
        <EmptyState icon="fa-hand" title={view === "abiertas" ? "Nadie está buscando por ahora" : "Todavía no has respondido"}>
          {view === "abiertas" ? "Te avisamos cuando alguien de tu zona busque una pieza de las marcas que manejas." : "Cuando respondas una solicitud aparecerá aquí."}
        </EmptyState>
      ) : (
        <div className="stack">
          {data.results.map((r) => (
            <article key={r.id} className={`card wanted-item ${r.id === highlight ? "highlight" : ""}`}>
              {r.image ? <img src={r.image} alt="" className="wanted-thumb" /> : <span className="wanted-thumb empty"><i className="fa-solid fa-gear" aria-hidden="true" /></span>}
              <div className="wanted-body">
                <strong>{r.title}</strong>
                <p className="muted small">
                  {[r.vehicle_label, r.category_name].filter(Boolean).join(" · ") || "Sin vehículo indicado"}
                </p>
                {r.details && <p className="small">{r.details}</p>}
                <small className="muted">
                  {r.buyer_name} · {r.city} · {timeAgo(r.created_at)} · {r.responses_count} respuesta(s)
                </small>
              </div>
              <div className="wanted-action">
                {r.my_response ? (
                  <span className={`badge ${r.my_response.is_chosen ? "badge-green" : "badge-teal"}`}>
                    {r.my_response.is_chosen ? "¡Te eligió!" : `Respondiste ${formatMoney(r.my_response.price)}`}
                  </span>
                ) : (
                  r.is_open && (
                    <button type="button" className="btn btn-accent btn-sm" onClick={() => setResponding(r)} disabled={data.responses_left === 0}>
                      La tengo
                    </button>
                  )
                )}
              </div>
            </article>
          ))}
        </div>
      )}

      {responding && (
        <RespondModal
          request={responding}
          myParts={myParts}
          onClose={() => setResponding(null)}
          onDone={(updated) => {
            setResponding(null);
            setData((d) => ({
              ...d,
              responses_left: d.responses_left === null ? null : Math.max(d.responses_left - 1, 0),
              results: d.results.map((x) => (x.id === updated.id ? updated : x)),
            }));
          }}
        />
      )}
    </div>
  );
}
