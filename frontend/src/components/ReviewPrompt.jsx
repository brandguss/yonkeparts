/**
 * Pide calificación y reseña de una o varias piezas. Lo usan el pedido entregado (Pago protegido)
 * y la compra por trato directo que el comprador confirmó. Es opcional: «Ahora no» lo oculta.
 * parts = [{ id, title }]
 */
import { useEffect, useState } from "react";
import { errorMessage } from "../api/client";
import { reviewApi } from "../api/services";
import { useToast } from "../context/ToastContext";
import { Field, StarRating } from "./common";

export default function ReviewPrompt({ parts, storageKey, focus, title = "¿Qué tal tu compra?", compact }) {
  const toast = useToast();
  const unique = parts.filter((p, i) => p.id && parts.findIndex((x) => x.id === p.id) === i);
  const ids = unique.map((p) => p.id).join(",");
  const [pending, setPending] = useState(null);
  const [forms, setForms] = useState({});
  const [hidden, setHidden] = useState(() => {
    try {
      return !focus && localStorage.getItem(storageKey) === "1";
    } catch {
      return false;
    }
  });

  useEffect(() => {
    // Solo las piezas que todavía no calificó
    Promise.all(unique.map((p) => reviewApi.list(p.id).then((d) => ((d.results || d).some((r) => r.is_mine) ? null : p)).catch(() => p))).then((list) =>
      setPending(list.filter(Boolean))
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ids]);

  useEffect(() => {
    if (focus && pending?.length) document.getElementById(`review-${storageKey}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [focus, pending, storageKey]);

  if (hidden || !pending || pending.length === 0) return null;

  const send = async (part) => {
    const form = forms[part.id] || {};
    if (!form.rating) return toast.error("Elige de 1 a 5 estrellas.");
    try {
      await reviewApi.create({ part: part.id, rating: form.rating, comment: form.comment || "" });
      toast.success("¡Gracias por tu reseña!", "complete");
      setPending((list) => list.filter((p) => p.id !== part.id));
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  return (
    <section className={`card review-prompt ${compact ? "compact" : ""}`} id={`review-${storageKey}`}>
      <h2>
        <i className="fa-solid fa-star" aria-hidden="true" /> {title}
      </h2>
      <p className="muted">Tu calificación ayuda a otros compradores y al vendedor. Es opcional.</p>
      {pending.map((part) => (
        <div key={part.id} className="review-part">
          <strong>{part.title}</strong>
          <StarRating value={forms[part.id]?.rating || 0} onChange={(rating) => setForms({ ...forms, [part.id]: { ...forms[part.id], rating } })} size="lg" />
          <Field htmlFor={`rv-${storageKey}-${part.id}`} optional label="Reseña">
            <textarea
              id={`rv-${storageKey}-${part.id}`}
              rows={2}
              maxLength={1000}
              placeholder="¿La pieza llegó como se describía? ¿Cómo te atendieron?"
              value={forms[part.id]?.comment || ""}
              onChange={(e) => setForms({ ...forms, [part.id]: { ...forms[part.id], comment: e.target.value } })}
            />
          </Field>
          <button className="btn btn-accent btn-sm align-start" onClick={() => send(part)}>
            Enviar calificación
          </button>
        </div>
      ))}
      <button
        className="link-btn"
        onClick={() => {
          try {
            localStorage.setItem(storageKey, "1");
          } catch {
            /* sin almacenamiento */
          }
          setHidden(true);
        }}
      >
        Ahora no
      </button>
    </section>
  );
}
