/**
 * Botones de contacto directo (WhatsApp, Llamar, Cómo llegar).
 * Cada clic se registra como contacto para las estadísticas del vendedor.
 * `target` es { part: id } | { store: slug } | { vehicle: id }.
 */
import { leadApi } from "../api/services";

export default function ContactButtons({ target, whatsapp, phone, directions, layout = "row", whatsappLabel = "WhatsApp" }) {
  if (!whatsapp && !phone && !directions) return null;
  const track = (kind) => leadApi.track(kind, target);
  const tel = phone ? `tel:${String(phone).replace(/[^\d+]/g, "")}` : null;

  return (
    <div className={`contact-buttons ${layout}`}>
      {whatsapp && (
        <a href={whatsapp} target="_blank" rel="noreferrer" className="btn btn-whatsapp btn-lg" onClick={() => track("whatsapp")}>
          <i className="fa-brands fa-whatsapp" aria-hidden="true" /> {whatsappLabel}
        </a>
      )}
      {tel && (
        <a href={tel} className="btn btn-dark btn-lg" onClick={() => track("llamada")}>
          <i className="fa-solid fa-phone" aria-hidden="true" /> Llamar
        </a>
      )}
      {directions && (
        <a href={directions} target="_blank" rel="noreferrer" className="btn btn-ghost btn-lg" onClick={() => track("como_llegar")}>
          <i className="fa-solid fa-route" aria-hidden="true" /> Cómo llegar
        </a>
      )}
    </div>
  );
}
