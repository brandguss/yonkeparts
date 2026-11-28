import { FEE_TEXT } from "../utils/fees";
import { useProtectedPayment } from "../utils/config";

/** Interruptor para que una tienda o un vendedor particular acepte Pago protegido. */
export default function ProtectedPaymentToggle({ checked, onChange, disabled, who = "tus clientes" }) {
  const enabled = useProtectedPayment();
  if (!enabled) return null;
  return (
    <label className="check privacy-toggle protected-toggle">
      <span className="switch">
        <input type="checkbox" checked={!!checked} disabled={disabled} onChange={() => onChange(!checked)} />
        <span aria-hidden="true" />
      </span>
      <span>
        <strong>
          <i className="fa-solid fa-shield-halved" aria-hidden="true" /> Aceptar Pago protegido
        </strong>
        <small className="muted">
          Además del contacto directo, {who} podrán pagar en línea y recoger con código QR. La tarifa ({FEE_TEXT}) la paga el
          comprador; tú recibes el precio completo de la pieza.
        </small>
      </span>
    </label>
  );
}
