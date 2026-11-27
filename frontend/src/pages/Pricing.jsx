import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { billingApi } from "../api/services";
import { Loader } from "../components/common";
import PlanCards from "../components/PlanCards";
import { useAuth } from "../context/AuthContext";
import { formatMoney } from "../utils/format";

/** Página pública de planes para vendedores (/vender). */
export default function Pricing() {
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
          <h1>Vende tus autopartes sin pagar por publicar</h1>
          <p>
            Publicar es gratis. Solo cobramos una comisión cuando vendes, y si vendes seguido, un plan te baja la
            comisión y te da más espacio.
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
            <i className="fa-solid fa-hand-holding-dollar" aria-hidden="true" />
            <strong>¿Cuándo conviene Pro?</strong>
            <p className="muted">
              Con el plan Gratis pagas 8% por venta y con Pro 5%. Si vendes más de unos $6,700 al mes, Pro ya te sale más barato, sin contar
              los destacados ni los lugares para tu equipo. Yonke conviene sobre Pro desde unos $23,400 al mes.
            </p>
          </div>
          <div>
            <i className="fa-solid fa-people-group" aria-hidden="true" />
            <strong>Trabaja en equipo</strong>
            <p className="muted">
              Invita a tus empleados con su propia cuenta, reparte los pedidos y decide quién ve las ganancias. Sin costo extra por persona.
            </p>
          </div>
          <div>
            <i className="fa-solid fa-shield-halved" aria-hidden="true" />
            <strong>Cobro seguro</strong>
            <p className="muted">El comprador paga en línea antes de recoger y la entrega se confirma con QR o código.</p>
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
