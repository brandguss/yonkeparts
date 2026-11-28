/** Donde trabajo: invitaciones pendientes y tiendas en las que soy parte del equipo. */
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { teamApi } from "../../api/services";
import { EmptyState, Loader, Modal } from "../../components/common";
import { PermissionTags, WorkMetrics } from "../../components/team";
import { useToast } from "../../context/ToastContext";
import { formatDate } from "../../utils/format";

function StoreLogo({ store }) {
  return <div className="avatar-sm">{store.logo ? <img src={store.logo} alt="" /> : <i className="fa-solid fa-store" aria-hidden="true" />}</div>;
}

export default function MyWork() {
  const toast = useToast();
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(null);
  const [leaving, setLeaving] = useState(null); // membresía a la que se le confirma la salida

  const load = () => teamApi.myWork().then(setData);
  useEffect(() => {
    load();
  }, []);

  const act = async (id, fn, message) => {
    setBusy(id);
    try {
      await fn();
      toast.success(message);
      await load();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  if (!data) return <Loader />;

  return (
    <div className="stack">
      <div>
        <h1>Tiendas donde trabajo</h1>
        <p className="muted">Aquí ves las tiendas que te sumaron a su equipo, lo que puedes hacer en cada una y tu trabajo.</p>
      </div>

      {data.invitations.length > 0 && (
        <section className="stack">
          <h2>Invitaciones</h2>
          {data.invitations.map((inv) => (
            <article key={inv.id} className="invite-card">
              <StoreLogo store={inv.store} />
              <div className="grow">
                <strong>{inv.store.name}</strong>
                <small className="muted">
                  Te invitó @{inv.invited_by || inv.owner} como {inv.title} · {formatDate(inv.created_at)}
                </small>
                <PermissionTags member={inv} />
              </div>
              <div className="row">
                <button className="btn btn-accent btn-sm" disabled={busy === inv.id} onClick={() => act(inv.id, () => teamApi.respond(inv.id, true), `Ya eres parte de ${inv.store.name}.`)}>
                  Aceptar
                </button>
                <button className="btn btn-ghost btn-sm" disabled={busy === inv.id} onClick={() => act(inv.id, () => teamApi.respond(inv.id, false), "Invitación rechazada.")}>
                  Rechazar
                </button>
              </div>
            </article>
          ))}
          <p className="muted small">
            Al aceptar, el dueño podrá ver tu puesto y tus métricas de trabajo, y tú verás los datos de los pedidos que atiendas. Consulta los{" "}
            <Link to="/terminos" className="link">Términos</Link> y el <Link to="/privacidad" className="link">Aviso de Privacidad</Link>.
          </p>
        </section>
      )}

      {data.stores.length ? (
        <div className="member-grid">
          {data.stores.map((m) => (
            <article key={m.id} className="member-card">
              <header className="member-head">
                <StoreLogo store={m.store} />
                <div className="member-id">
                  <strong>{m.store.name}</strong>
                  <small className="muted">
                    {m.title}
                    {m.is_champion && " · Champion"} · desde {formatDate(m.joined_at)}
                  </small>
                </div>
              </header>
              <WorkMetrics open={m.open_orders} month={m.completed_month} total={m.completed_total} />
              <PermissionTags member={m} />
              <footer className="row wrap">
                {m.can_manage_orders && (
                  <Link to={`/panel/pedidos?vista=tiendas&store=${m.store.slug}`} className="btn btn-dark btn-sm">
                    <i className="fa-solid fa-clipboard-list" aria-hidden="true" /> Ver pedidos
                  </Link>
                )}
                {m.can_manage_parts && (
                  <Link to={`/panel/publicar?tienda=${m.store.slug}`} className="btn btn-ghost btn-sm">
                    <i className="fa-solid fa-plus" aria-hidden="true" /> Publicar pieza
                  </Link>
                )}
                <button className="btn btn-ghost btn-sm danger leave-btn" disabled={busy === m.id} onClick={() => setLeaving(m)}>
                  <i className="fa-solid fa-right-from-bracket" aria-hidden="true" /> Salir del equipo
                </button>
              </footer>
            </article>
          ))}
        </div>
      ) : (
        !data.invitations.length && (
          <EmptyState icon="fa-id-badge" title="Aún no trabajas en ninguna tienda">
            Cuando el dueño de una tienda te invite con tu usuario o correo, aparecerá aquí para que la aceptes.
          </EmptyState>
        )
      )}

      <Modal open={Boolean(leaving)} onClose={() => setLeaving(null)} title="Salir del equipo">
        {leaving && (
          <div className="stack confirm-leave">
            <div className="confirm-icon" aria-hidden="true">
              <i className="fa-solid fa-right-from-bracket" />
            </div>
            <p>
              Vas a dejar de formar parte del equipo de <strong>{leaving.store.name}</strong>.
            </p>
            <ul className="muted">
              {leaving.open_orders > 0 && <li>Tus {leaving.open_orders} pedido(s) en proceso quedarán sin asignar.</li>}
              <li>Ya no verás los pedidos ni las piezas de la tienda.</li>
              <li>Tu historial de trabajo se conserva. El dueño puede volver a invitarte.</li>
            </ul>
            <div className="row-end">
              <button className="btn btn-ghost" onClick={() => setLeaving(null)}>Cancelar</button>
              <button
                className="btn btn-danger"
                disabled={busy === leaving.id}
                onClick={async () => {
                  await act(leaving.id, () => teamApi.leave(leaving.id), `Saliste del equipo de ${leaving.store.name}.`);
                  setLeaving(null);
                }}
              >
                Sí, salir del equipo
              </button>
            </div>
          </div>
        )}
      </Modal>

      {data.former.length > 0 && (
        <p className="muted small">Formaste parte de: {data.former.map((m) => m.store.name).join(", ")}.</p>
      )}
    </div>
  );
}
