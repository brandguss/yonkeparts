import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { billingApi } from "../../api/services";
import CardForm from "../../components/CardForm";
import { Loader, Modal } from "../../components/common";
import PlanCards from "../../components/PlanCards";
import { FiscalForm, InvoiceCell } from "../../components/Invoicing";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { formatDate, formatMoney } from "../../utils/format";

function Meter({ label, used, max }) {
  const pct = max ? Math.min((used / max) * 100, 100) : 8;
  return (
    <div className="meter">
      <div className="meter-head">
        <span>{label}</span>
        <strong>
          {used} / {max ?? "∞"}
        </strong>
      </div>
      <div className={`meter-bar ${max && used >= max ? "full" : ""}`}>
        <span style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export default function MyPlan() {
  const toast = useToast();
  const { refreshUser } = useAuth();
  const [data, setData] = useState(null);
  const [plans, setPlans] = useState([]);
  const [choosing, setChoosing] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = () => billingApi.me().then(setData);
  useEffect(() => {
    load();
    billingApi.plans().then((d) => setPlans(d.plans));
  }, []);

  const subscribe = async (card) => {
    setBusy(true);
    try {
      await billingApi.subscribe({ plan: choosing.code, ...card });
      toast.success(`¡Listo! Ya tienes el plan ${choosing.name}.`);
      setChoosing(null);
      load();
      refreshUser();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const cancel = async () => {
    if (!window.confirm("Tu plan seguirá activo hasta el fin del periodo pagado y después pasarás a Gratis. ¿Cancelar?")) return;
    try {
      await billingApi.cancel();
      toast.success("Plan cancelado. Sigue vigente hasta el fin del periodo.");
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  if (!data) return <Loader />;
  const { plan, subscription, usage } = data;

  return (
    <div className="stack">
      <h1>Mi plan</h1>
      <div className="card plan-status">
        <div className="plan-status-head">
          <div>
            <small className="muted">Plan actual</small>
            <h2>{plan.name}</h2>
            <p className="muted">
              Sin comisión por venta
              {subscription?.is_current && Number(plan.price_monthly) > 0 && (
                <>
                  {" · "}
                  {subscription.status === "cancelada" ? "Termina" : "Vence"} el {formatDate(subscription.current_period_end)}
                </>
              )}
            </p>
          </div>
          {subscription?.is_current && subscription.status === "activa" && Number(plan.price_monthly) > 0 && (
            <button className="btn btn-ghost btn-sm" onClick={cancel}>
              Cancelar plan
            </button>
          )}
        </div>
        <div className="meters">
          <Meter label="Piezas activas" used={usage.active_parts} max={usage.max_active_parts} />
          <Meter label="Tiendas" used={usage.stores} max={usage.max_stores} />
          <Meter label="Destacados del mes" used={usage.boosts_used} max={usage.boosts_included || 0} />
          <Meter label="Autos en venta" used={usage.vehicle_listings} max={usage.max_vehicle_listings} />
        </div>
      </div>

      {data.boosts.length > 0 && (
        <div className="card">
          <h2>Piezas destacadas</h2>
          <ul className="boost-list">
            {data.boosts.map((b) => (
              <li key={b.id}>
                <i className="fa-solid fa-rocket" aria-hidden="true" />
                <Link to={`/partes/${b.part}`}>{b.part_title}</Link>
                <small className="muted">
                  {b.source_label} · hasta {formatDate(b.ends_at, true)}
                </small>
              </li>
            ))}
          </ul>
        </div>
      )}

      <h2>Cambiar de plan</h2>
      <PlanCards plans={plans} currentCode={plan.code} onChoose={setChoosing} busyCode={busy && choosing?.code} />
      <p className="muted small">
        Destacado individual: {formatMoney(data.boost_price)} por {data.boost_days} días. Destaca piezas desde <Link to="/panel/piezas">Mis piezas</Link>.
      </p>

      <FiscalForm
        fiscal={data.fiscal}
        regimes={data.regimes}
        testMode={data.invoicing_test_mode}
        onSaved={(fiscal) => setData((d) => ({ ...d, fiscal }))}
      />

      {data.charges.length > 0 && (
        <div className="card">
          <h2>Mis pagos a YonkeParts</h2>
          <div className="table-wrap">
            <table className="table">
              <tbody>
                {data.charges.map((c) => (
                  <tr key={c.id}>
                    <td>{formatDate(c.created_at, true)}</td>
                    <td>{c.description}</td>
                    <td>{c.card_last4 && `•••• ${c.card_last4}`}</td>
                    <td>
                      <strong>{formatMoney(c.amount)}</strong>
                    </td>
                    <td>
                      <InvoiceCell
                        charge={c}
                        hasFiscal={!!data.fiscal}
                        onUpdated={(updated) => setData((d) => ({ ...d, charges: d.charges.map((x) => (x.id === updated.id ? updated : x)) }))}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <Modal open={!!choosing} onClose={() => setChoosing(null)} title={choosing ? `Plan ${choosing.name}: ${formatMoney(choosing.price_monthly)} al mes` : ""}>
        {choosing && (
          <CardForm
            compact
            submitLabel={`Pagar ${formatMoney(choosing.price_monthly)}`}
            busy={busy}
            onSubmit={subscribe}
            legalNote={`Cargo único de ${formatMoney(choosing.price_monthly)} por 30 días. No se renueva automáticamente y puedes cancelar cuando quieras.`}
          />
        )}
      </Modal>
    </div>
  );
}

/** Modal para destacar una pieza (usa crédito del plan o cobra el destacado). */
export function BoostModal({ part, onClose, onDone }) {
  const toast = useToast();
  const [info, setInfo] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (part) billingApi.me().then(setInfo);
  }, [part]);

  const boost = async (card = {}) => {
    setBusy(true);
    try {
      const res = await billingApi.boost({ part: part.id, ...card });
      toast.success(`«${part.title}» destacada hasta el ${formatDate(res.ends_at)}.`);
      onDone?.();
      onClose();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open={!!part} onClose={onClose} title="Destacar pieza">
      {!info ? (
        <Loader />
      ) : (
        <div className="stack">
          <p>
            <strong>{part.title}</strong> aparecerá primero en las búsquedas y en «Destacados» del inicio durante {info.boost_days} días.
          </p>
          {info.usage.boosts_left > 0 ? (
            <>
              <p className="muted">
                Te quedan {info.usage.boosts_left} destacado(s) incluidos en tu plan este mes.
              </p>
              <button className="btn btn-accent btn-block" disabled={busy} onClick={() => boost()}>
                <i className="fa-solid fa-rocket" aria-hidden="true" /> Usar un destacado de mi plan
              </button>
            </>
          ) : (
            <>
              <p className="muted">
                Costo: {formatMoney(info.boost_price)}. ¿Destacas seguido? <Link to="/panel/plan">El plan Pro incluye 5 al mes.</Link>
              </p>
              <CardForm
                compact
                submitLabel={`Pagar ${formatMoney(info.boost_price)}`}
                busy={busy}
                onSubmit={boost}
                legalNote={`Cargo único de ${formatMoney(info.boost_price)} por ${info.boost_days} días de destacado.`}
              />
            </>
          )}
        </div>
      )}
    </Modal>
  );
}
