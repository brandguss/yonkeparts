/**
 * Formulario de tarjeta de PRUEBA reutilizable (checkout, planes y destacados).
 * onSubmit recibe { token, card_brand, card_last4, holder_name } ya validado.
 */
import { useState } from "react";
import { Link } from "react-router-dom";
import { useToast } from "../context/ToastContext";
import { TEST_CARDS, cardBrand, formatCardNumber, formatExpiry, tokenizeTestCard } from "../utils/payments";
import { Field } from "./common";

const BRAND_ICONS = { visa: "fa-cc-visa", mastercard: "fa-cc-mastercard", amex: "fa-cc-amex" };

export default function CardForm({ submitLabel, busy, onSubmit, compact = false, legalNote }) {
  const toast = useToast();
  const [card, setCard] = useState({ holder: "", number: "", expiry: "", cvc: "" });
  const brand = cardBrand(card.number);

  const submit = (e) => {
    e.preventDefault();
    try {
      onSubmit(tokenizeTestCard(card));
    } catch (err) {
      toast.error(err.message);
    }
  };

  return (
    <form className="card-form" onSubmit={submit} noValidate>
      <div className="test-mode">
        <i className="fa-solid fa-flask" aria-hidden="true" />
        <div>
          <strong>Modo de pruebas</strong>
          <p>No se cobra dinero real. Usa cualquier fecha futura y cualquier CVC.</p>
          <ul>
            {TEST_CARDS.slice(0, compact ? 2 : 4).map((c) => (
              <li key={c.number}>
                <button type="button" className="link-btn" onClick={() => setCard({ ...card, number: c.number })}>
                  {c.number}
                </button>{" "}
                <span className="muted">{c.result}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
      <Field label="Nombre en la tarjeta" htmlFor="cf-holder">
        <input id="cf-holder" autoComplete="cc-name" value={card.holder} onChange={(e) => setCard({ ...card, holder: e.target.value })} />
      </Field>
      <Field label="Número de tarjeta" htmlFor="cf-number">
        <div className="input-icon">
          <input
            id="cf-number"
            inputMode="numeric"
            autoComplete="cc-number"
            placeholder="0000 0000 0000 0000"
            value={card.number}
            onChange={(e) => setCard({ ...card, number: formatCardNumber(e.target.value) })}
          />
          <i className={`fa-brands ${BRAND_ICONS[brand] || "fa-cc-stripe"}`} aria-hidden="true" />
        </div>
      </Field>
      <div className="row">
        <Field label="Vence" htmlFor="cf-exp">
          <input id="cf-exp" inputMode="numeric" autoComplete="cc-exp" placeholder="MM/AA" value={card.expiry} onChange={(e) => setCard({ ...card, expiry: formatExpiry(e.target.value) })} />
        </Field>
        <Field label="CVC" htmlFor="cf-cvc">
          <input id="cf-cvc" inputMode="numeric" autoComplete="cc-csc" maxLength={4} placeholder="123" value={card.cvc} onChange={(e) => setCard({ ...card, cvc: e.target.value.replace(/\D/g, "") })} />
        </Field>
      </div>
      <button className="btn btn-accent btn-block btn-lg" disabled={busy}>
        {busy ? "Procesando pago…" : submitLabel}
      </button>
      <small className="muted center">
        <i className="fa-solid fa-lock" aria-hidden="true" /> El número de tu tarjeta no se guarda en YonkeParts.
        {legalNote && (
          <>
            <br />
            {legalNote}
          </>
        )}{" "}
        Al pagar aceptas los <Link to="/terminos" target="_blank" rel="noreferrer">Términos y Condiciones</Link>.
      </small>
    </form>
  );
}
