/** Estadísticas de contactos: la prueba de cuántos clientes te trae YonkeParts. */
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { leadApi } from "../../api/services";
import { EmptyState, Loader } from "../../components/common";

const RANGES = [
  [7, "7 días"],
  [30, "30 días"],
  [90, "90 días"],
];

const KINDS = [
  ["vista", "Vistas", "fa-eye"],
  ["whatsapp", "WhatsApp", "fa-brands fa-whatsapp"],
  ["llamada", "Llamadas", "fa-phone"],
  ["como_llegar", "Cómo llegar", "fa-route"],
];

/** Barras por día: contactos (sólido) sobre vistas (claro). */
function DailyChart({ daily }) {
  if (!daily.length) return <p className="muted">Todavía no hay actividad en este periodo.</p>;
  const max = Math.max(...daily.map((d) => d.views), 1);
  return (
    <figure className="daily-chart">
      <div className="daily-bars" role="img" aria-label="Vistas y contactos por día">
        {daily.map((d) => (
          <div key={d.day} className="daily-col" title={`${d.day}: ${d.views} vistas, ${d.contacts} contactos`}>
            <span className="bar views" style={{ height: `${(d.views / max) * 100}%` }} />
            <span className="bar contacts" style={{ height: `${(d.contacts / max) * 100}%` }} />
          </div>
        ))}
      </div>
      <figcaption className="chart-legend">
        <span><i className="dot views" /> Vistas</span>
        <span><i className="dot contacts" /> Contactos</span>
        <span className="muted">
          {daily[0].day} – {daily[daily.length - 1].day}
        </span>
      </figcaption>
    </figure>
  );
}

export default function Stats() {
  const [days, setDays] = useState(30);
  const [data, setData] = useState(null);

  useEffect(() => {
    setData(null);
    leadApi.stats({ days }).then(setData);
  }, [days]);

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Estadísticas</h1>
          <p className="muted">Cuántas personas vieron tus publicaciones y cuántas te contactaron.</p>
        </div>
        <div className="chip-toggle" role="tablist" aria-label="Periodo">
          {RANGES.map(([value, label]) => (
            <button key={value} className={days === value ? "active" : ""} onClick={() => setDays(value)}>
              {label}
            </button>
          ))}
        </div>
      </div>

      {!data ? (
        <Loader />
      ) : (
        <>
          <div className="stat-row">
            <div className="stat stat-money">
              <strong>{data.contacts}</strong>
              <span>clientes te contactaron</span>
            </div>
            {KINDS.map(([key, label, icon]) => (
              <div key={key} className="stat">
                <strong>{data.totals[key]}</strong>
                <span>
                  <i className={icon.includes("fa-brands") ? icon : `fa-solid ${icon}`} aria-hidden="true" /> {label}
                </span>
              </div>
            ))}
            <div className="stat">
              <strong>{data.contact_rate}%</strong>
              <span>de las vistas terminan en contacto</span>
            </div>
            <div className="stat stat-money">
              <strong>{data.sales.total}</strong>
              <span>
                ventas ({data.sales.direct} por fuera, {data.sales.online} con Pago protegido)
              </span>
            </div>
            <div className="stat">
              <strong>{data.sale_rate}%</strong>
              <span>de los contactos terminan en venta</span>
            </div>
          </div>

          {data.full ? (
            <>
              <section className="card">
                <h2>Día por día</h2>
                <DailyChart daily={data.daily} />
              </section>

              <section className="card">
                <h2>Piezas que más clientes atraen</h2>
                {data.top_parts.length ? (
                  <table className="table">
                    <thead>
                      <tr>
                        <th>Pieza</th>
                        <th className="num">Vistas</th>
                        <th className="num">Contactos</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.top_parts.map((p) => (
                        <tr key={p.part_id}>
                          <td>
                            <Link to={`/partes/${p.part_id}`} className="link">{p.part__title}</Link>
                          </td>
                          <td className="num">{p.views}</td>
                          <td className="num"><strong>{p.contacts}</strong></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <p className="muted">Aún no hay piezas con actividad en este periodo.</p>
                )}
              </section>

              {data.by_store?.length > 1 && (
                <section className="card">
                  <h2>Por tienda</h2>
                  <table className="table">
                    <tbody>
                      {data.by_store.map((s) => (
                        <tr key={s.store__slug || "particular"}>
                          <td>{s.store__name || "A mi nombre"}</td>
                          <td className="num">{s.views} vistas</td>
                          <td className="num"><strong>{s.contacts} contactos</strong></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </section>
              )}
            </>
          ) : (
            <EmptyState
              icon="fa-chart-column"
              title="Ve qué piezas te traen más clientes"
              action={<Link to="/panel/plan" className="btn btn-accent">Ver planes Pro y Yonke</Link>}
            >
              Con tu plan {data.plan} ves los totales. Pro y Yonke agregan la gráfica día por día, las piezas que más contactos generan y el
              desglose por tienda.
            </EmptyState>
          )}
          {data.sales.direct === 0 && data.contacts > 0 && (
            <p className="note-box">
              <i className="fa-solid fa-handshake" aria-hidden="true" />
              <span>
                ¿Cerraste ventas por WhatsApp? Regístralas con «Vendí por fuera» en <Link to="/panel/piezas" className="link">Mis piezas</Link> para ver
                cuántos contactos terminan en venta.
              </span>
            </p>
          )}
          <p className="muted small">
            Los números son aproximados: cuentan una vez por persona cada 30 minutos (las vistas, una vez al día) y no incluyen tus propias
            visitas.
          </p>
        </>
      )}
    </div>
  );
}
