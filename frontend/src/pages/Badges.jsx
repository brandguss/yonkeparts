/** Qué significa cada insignia: Oficial, Verificado, planes, Pago protegido y Champion. */
import { Link } from "react-router-dom";
import { BADGE_TEXT } from "../components/common";
import { FEE_TEXT } from "../utils/fees";
import { useProtectedPayment } from "../utils/config";

const BADGES = [
  {
    chip: <span className="verified official"><i className="fa-solid fa-shield-halved" aria-hidden="true" /> Oficial</span>,
    title: "Tienda Oficial",
    text: BADGE_TEXT.official,
    how: "Solo la tiene la tienda de YonkeParts. No se puede solicitar.",
  },
  {
    chip: <span className="verified"><i className="fa-solid fa-circle-check" aria-hidden="true" /> Verificado</span>,
    title: "Vendedor o tienda verificada",
    text: BADGE_TEXT.verified,
    how: "La otorga el equipo de YonkeParts después de revisar una identificación, un comprobante de domicilio y fotos del local. La retira si recibe reportes confirmados.",
  },
  {
    chip: <span className="plan-badge"><i className="fa-solid fa-bolt" aria-hidden="true" /> Pro</span>,
    title: "Plan Pro o Yonke",
    text: "El vendedor paga un plan mensual. Indica que publica de forma constante y tiene más herramientas; no significa que YonkeParts lo haya verificado.",
    how: "Se activa al contratar un plan en «Mi plan».",
  },
  {
    protectedOnly: true,
    chip: <span className="protected-chip"><i className="fa-solid fa-shield-halved" aria-hidden="true" /> Pago protegido</span>,
    title: "Acepta Pago protegido",
    text: `Puedes pagar en línea y recoger con código QR. Si no te entregan la pieza, se te devuelve todo. Tiene una tarifa de ${FEE_TEXT} que paga el comprador.`,
    how: "Cada tienda o pieza decide si lo acepta. Sin esta insignia, el trato es directo con el vendedor.",
  },
  {
    chip: <span className="badge badge-teal"><i className="fa-solid fa-medal" aria-hidden="true" /> Champion</span>,
    title: "Champion de la tienda",
    text: "Empleado o experto que la tienda presenta en su página (por ejemplo, el especialista en sistema eléctrico).",
    how: "Lo elige el dueño de la tienda desde «Mi equipo».",
  },
];

export default function BadgesPage() {
  const protectedPayment = useProtectedPayment();
  return (
    <div className="container page legal-page">
      <h1>¿Qué significa cada insignia?</h1>
      <p className="muted">Para que sepas con quién estás tratando antes de comprar.</p>
      <ul className="badge-list">
        {BADGES.filter((b) => !b.protectedOnly || protectedPayment).map((b) => (
          <li key={b.title} className="card">
            <div className="badge-list-chip">{b.chip}</div>
            <div>
              <h2>{b.title}</h2>
              <p>{b.text}</p>
              <p className="muted small">{b.how}</p>
            </div>
          </li>
        ))}
      </ul>
      <p className="muted small">
        Ninguna insignia sustituye revisar la pieza antes de pagar. Si algo no cuadra, <Link to="/terminos" className="link">consulta los Términos</Link> o reporta la
        publicación.
      </p>
    </div>
  );
}
