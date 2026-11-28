import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { billingApi } from "../api/services";
import { Loader } from "../components/common";
import PlanCards from "../components/PlanCards";
import { useAuth } from "../context/AuthContext";
import { formatMoney } from "../utils/format";
import { FEE_TEXT } from "../utils/fees";
import { useProtectedPayment } from "../utils/config";

/** Página pública de planes para vendedores (/vender). */
export default function Pricing() {
  const protectedPayment = useProtectedPayment();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  useEffect(() => {
    billingApi.plans().then(setData);
  }, []);
  if (!data) return <Loader />;

  return (
    <div className="pricing-page">
      <section className="pricing-hero">
        <div className="container">
          <h1>Vende tus autopartes sin comisiones</h1>
          <p>
            Publica gratis y recibe a tus clientes directo en tu WhatsApp. Lo que vendes es tuyo completo. Si quieres más espacio,
            estadísticas y equipo, hay un plan para ti.
          </p>
        </div>
      </section>
      <div className="container section">
        <PlanCards plans={data.plans} onChoose={() => navigate(user ? "/panel/plan" : "/registro", { state: { from: "/panel/plan" } })} />
        <div className="pricing-extra">
          <div>
            <i className="fa-solid fa-rocket" aria-hidden="true" />
            <strong>Destacados</strong>
            <p className="muted">
              Pon una pieza arriba en las búsquedas y en el inicio por {data.boost_days} días por {formatMoney(data.boost_price)}. Los planes Pro y Yonke
              incluyen destacados cada mes.
            </p>
          </div>
          <div>
            <i className="fa-solid fa-chart-column" aria-hidden="true" />
            <strong>Ve cuántos clientes te llegan</strong>
            <p className="muted">
              Cada vista, mensaje de WhatsApp, llamada y «cómo llegar» se cuenta. Todos reciben su reporte cada mes; con Pro y Yonke ves
              además qué piezas te traen más clientes.
            </p>
          </div>
          {protectedPayment && (
            <div>
              <i className="fa-solid fa-shield-halved" aria-hidden="true" />
              <strong>Pago protegido, si tú quieres</strong>
              <p className="muted">
                Actívalo y tus clientes podrán pagar en línea y recoger con QR. La tarifa ({FEE_TEXT}) la paga quien lo elige; tú
                recibes el precio completo.
              </p>
            </div>
          )}
          <div>
            <i className="fa-solid fa-people-group" aria-hidden="true" />
            <strong>Trabaja en equipo</strong>
            <p className="muted">
              Invita a tus empleados con su propia cuenta, reparte los pedidos y decide quién ve las ganancias. Sin costo extra por persona.
            </p>
          </div>
        </div>
        <div className="center">
          <Link to={user ? "/panel/publicar" : "/registro"} className="btn btn-accent btn-lg">
            Publicar mi primera pieza
          </Link>
        </div>
      </div>
    </div>
  );
}
