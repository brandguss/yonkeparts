/** Mi equipo: el dueño invita, da de alta o baja, define privilegios y ve el trabajo de cada persona. */
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { storeApi, teamApi } from "../../api/services";
import { EmptyState, Field, Loader, Modal } from "../../components/common";
import { PERMISSIONS, WorkMetrics } from "../../components/team";
import { useToast } from "../../context/ToastContext";
import { formatDate, formatMoney } from "../../utils/format";

const EMPTY_INVITE = {
  login: "",
  title: "Empleado",
  specialty: "",
  is_champion: false,
  can_manage_orders: true,
  can_assign_orders: false,
  can_manage_parts: false,
  can_cancel_orders: false,
  can_view_finances: false,
};

function Switch({ checked, onChange, disabled, label }) {
  return (
    <label className="switch">
      <input type="checkbox" checked={!!checked} disabled={disabled} onChange={onChange} aria-label={label} />
      <span aria-hidden="true" />
    </label>
  );
}

/** Formulario de invitación con privilegios. */
function InviteModal({ open, onClose, store, onInvited }) {
  const toast = useToast();
  const [form, setForm] = useState(EMPTY_INVITE);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const set = (key, value) => setForm((f) => ({ ...f, [key]: value }));

  useEffect(() => {
    if (open) {
      setForm(EMPTY_INVITE);
      setError("");
    }
  }, [open]);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const member = await teamApi.invite(store.slug, form);
      toast.success(`Invitación enviada a ${member.user.username}.`);
      onInvited();
      onClose();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open={open} onClose={onClose} title={`Invitar a ${store?.name || "mi tienda"}`}>
      <form className="stack" onSubmit={submit}>
        <Field label="Usuario o correo" htmlFor="inv-login" hint="La persona debe tener una cuenta en YonkeParts." error={error}>
          <input id="inv-login" required value={form.login} onChange={(e) => set("login", e.target.value)} autoComplete="off" />
        </Field>
        <div className="form-grid">
          <Field label="Puesto" htmlFor="inv-title">
            <input id="inv-title" maxLength={60} value={form.title} onChange={(e) => set("title", e.target.value)} />
          </Field>
          <Field label="Especialidad" htmlFor="inv-spec" optional>
            <input id="inv-spec" maxLength={80} placeholder="Motores, eléctrico, carrocería…" value={form.specialty} onChange={(e) => set("specialty", e.target.value)} />
          </Field>
        </div>
        <label className="perm-row">
          <Switch checked={form.is_champion} onChange={() => set("is_champion", !form.is_champion)} label="Champion" />
          <span>
            <strong>Champion</strong>
            <small className="muted">Aparece en la página pública de la tienda como experto.</small>
          </span>
        </label>
        <fieldset className="perm-list">
          <legend>Privilegios</legend>
          {PERMISSIONS.map(([key, label, help]) => (
            <label key={key} className="perm-row">
              <Switch checked={form[key]} onChange={() => set(key, !form[key])} label={label} />
              <span>
                <strong>{label}</strong>
                <small className="muted">{help}</small>
              </span>
            </label>
          ))}
        </fieldset>
        <button className="btn btn-accent btn-lg" disabled={busy}>
          {busy ? "Enviando…" : "Enviar invitación"}
        </button>
      </form>
    </Modal>
  );
}

/** Tarjeta de una persona del equipo con sus privilegios editables. */
function MemberCard({ member, onSaved, onRemoved }) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const active = member.status === "activo";
  const invited = member.status === "invitado";

  const patch = async (payload, message) => {
    setBusy(true);
    try {
      const updated = await teamApi.updateMember(member.id, payload);
      onSaved(updated);
      if (message) toast.success(message);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const cancelInvite = async () => {
    setBusy(true);
    try {
      await teamApi.cancelInvite(member.id);
      onRemoved(member.id);
      toast.success("Invitación cancelada.");
    } catch (err) {
      toast.error(errorMessage(err));
      setBusy(false);
    }
  };

  return (
    <article className={`member-card status-${member.status}`}>
      <header className="member-head">
        <div className="avatar-sm">
          {member.user.avatar ? <img src={member.user.avatar} alt="" /> : <span>{member.user.username[0].toUpperCase()}</span>}
        </div>
        <div className="member-id">
          <strong>{member.user.first_name || member.user.username}</strong>
          <small className="muted">
            @{member.user.username} · {member.title}
            {member.specialty && ` · ${member.specialty}`}
          </small>
        </div>
        <span className={`member-status ${member.status}`}>{member.status_label}</span>
      </header>

      {active && <WorkMetrics open={member.open_orders} month={member.completed_month} total={member.completed_total} />}
      {invited && <p className="muted small">Invitado el {formatDate(member.created_at)}. Esperando que acepte.</p>}
      {member.status === "baja" && member.left_at && <p className="muted small">Dado de baja el {formatDate(member.left_at)}.</p>}

      <details className="member-perms">
        <summary>Privilegios y perfil</summary>
        <label className="perm-row">
          <Switch checked={member.is_champion} disabled={busy} onChange={() => patch({ is_champion: !member.is_champion })} label="Champion" />
          <span>
            <strong>Champion</strong>
            <small className="muted">Se muestra en la página de la tienda.</small>
          </span>
        </label>
        {PERMISSIONS.map(([key, label, help]) => (
          <label key={key} className="perm-row">
            <Switch checked={member[key]} disabled={busy} onChange={() => patch({ [key]: !member[key] })} label={label} />
            <span>
              <strong>{label}</strong>
              <small className="muted">{help}</small>
            </span>
          </label>
        ))}
      </details>

      <footer className="row wrap">
        {active && (
          <button className="btn btn-ghost btn-sm danger" disabled={busy} onClick={() => patch({ status: "baja" }, `${member.user.username} fue dado de baja.`)}>
            <i className="fa-solid fa-user-minus" aria-hidden="true" /> Dar de baja
          </button>
        )}
        {member.status === "baja" && (
          <button className="btn btn-dark btn-sm" disabled={busy} onClick={() => patch({ status: "activo" }, `${member.user.username} está activo otra vez.`)}>
            <i className="fa-solid fa-user-check" aria-hidden="true" /> Dar de alta
          </button>
        )}
        {invited && (
          <button className="btn btn-ghost btn-sm" disabled={busy} onClick={cancelInvite}>
            Cancelar invitación
          </button>
        )}
      </footer>
    </article>
  );
}

/** Resumen de la tienda: pedidos por estado, sin asignar y ganancias. */
function StoreDashboard({ slug, refreshKey }) {
  const [data, setData] = useState(null);
  useEffect(() => {
    teamApi.dashboard(slug).then(setData);
  }, [slug, refreshKey]);
  if (!data) return null;
  const s = data.by_status;
  return (
    <div className="stat-row">
      <Link to={`/panel/pedidos?vista=tiendas&store=${slug}&scope=unassigned`} className={`stat ${data.unassigned ? "attention" : ""}`}>
        <strong>{data.unassigned}</strong>
        <span>pedidos sin asignar</span>
      </Link>
      <div className="stat">
        <strong>{s.pagado + s.alistando + s.lista}</strong>
        <span>en proceso</span>
      </div>
      <div className="stat">
        <strong>{s.entregada}</strong>
        <span>entregados</span>
      </div>
      {data.finances && (
        <div className="stat stat-money">
          <strong>{formatMoney(data.finances.payout)}</strong>
          <span>ganancia de la tienda (30 días)</span>
        </div>
      )}
    </div>
  );
}

export default function Team() {
  const [stores, setStores] = useState(null);
  const [slug, setSlug] = useState("");
  const [team, setTeam] = useState(null);
  const [inviteOpen, setInviteOpen] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const [showFormer, setShowFormer] = useState(false);

  useEffect(() => {
    storeApi.mine().then((list) => {
      const active = list.filter((s) => s.is_active);
      setStores(active);
      if (active.length) setSlug(active[0].slug);
    });
  }, []);

  const load = useCallback(() => {
    if (!slug) return;
    setTeam(null);
    teamApi.members(slug).then(setTeam);
  }, [slug]);

  useEffect(load, [load]);

  if (!stores) return <Loader />;
  if (!stores.length) {
    return (
      <EmptyState icon="fa-people-group" title="Primero abre una tienda" action={<Link to="/panel/tiendas" className="btn btn-accent">Abrir mi tienda</Link>}>
        Tu equipo trabaja dentro de una tienda. Cuando tengas una, aquí podrás invitar a tus empleados.
      </EmptyState>
    );
  }

  const store = stores.find((s) => s.slug === slug);
  const replace = (updated) => {
    setTeam((t) => ({ ...t, members: t.members.map((m) => (m.id === updated.id ? { ...m, ...updated } : m)) }));
    setRefreshKey((k) => k + 1);
  };
  const remove = (id) => setTeam((t) => ({ ...t, members: t.members.filter((m) => m.id !== id), seats_used: t.seats_used - 1 }));
  const current = team?.members.filter((m) => m.status !== "baja") || [];
  const former = team?.members.filter((m) => m.status === "baja") || [];
  const full = team && team.seats_used >= team.seats_max;

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Mi equipo</h1>
          <p className="muted">Invita a tus empleados, decide qué puede hacer cada quien y reparte los pedidos.</p>
        </div>
        <button className="btn btn-accent" onClick={() => setInviteOpen(true)} disabled={!team || full}>
          <i className="fa-solid fa-user-plus" aria-hidden="true" /> Invitar persona
        </button>
      </div>

      {stores.length > 1 && (
        <div className="chip-toggle" role="tablist" aria-label="Tienda">
          {stores.map((s) => (
            <button key={s.slug} className={s.slug === slug ? "active" : ""} onClick={() => setSlug(s.slug)}>
              {s.name}
            </button>
          ))}
        </div>
      )}

      <StoreDashboard slug={slug} refreshKey={refreshKey} />

      {!team ? (
        <Loader />
      ) : (
        <>
          <p className={`seat-meter ${full ? "full" : ""}`}>
            <i className="fa-solid fa-chair" aria-hidden="true" /> {team.seats_used} de {team.seats_max} lugares de equipo usados en tus tiendas.
            {full && (
              <>
                {" "}
                <Link to="/panel/plan" className="link">Mejora tu plan</Link> para sumar más personas.
              </>
            )}
          </p>
          {current.length ? (
            <div className="member-grid">
              {current.map((m) => (
                <MemberCard key={m.id} member={m} onSaved={replace} onRemoved={remove} />
              ))}
            </div>
          ) : (
            <EmptyState icon="fa-people-group" title="Aún no tienes equipo">
              Invita a alguien con su usuario o correo. Podrá atender los pedidos de {store?.name} desde su propia cuenta.
            </EmptyState>
          )}
          {former.length > 0 && (
            <section className="stack">
              <button className="link-btn" onClick={() => setShowFormer((v) => !v)}>
                {showFormer ? "Ocultar" : "Ver"} personas dadas de baja ({former.length})
              </button>
              {showFormer && (
                <div className="member-grid">
                  {former.map((m) => (
                    <MemberCard key={m.id} member={m} onSaved={replace} onRemoved={remove} />
                  ))}
                </div>
              )}
            </section>
          )}
        </>
      )}

      <InviteModal open={inviteOpen} onClose={() => setInviteOpen(false)} store={store} onInvited={load} />
    </div>
  );
}
