import { useEffect, useState } from "react";
import { errorMessage } from "../../api/client";
import { panelApi } from "../../api/services";
import { Loader, Pagination } from "../../components/common";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { formatDate, ROLE_LABELS } from "../../utils/format";

export default function AdminUsers() {
  const { user: me } = useAuth();
  const toast = useToast();
  const [data, setData] = useState(null);
  const [search, setSearch] = useState("");
  const [role, setRole] = useState("");
  const [page, setPage] = useState(1);

  const load = () => panelApi.users({ search: search || undefined, role: role || undefined, page }).then(setData);
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [role, page]);

  const update = async (u, payload, message) => {
    try {
      const updated = await panelApi.updateUser(u.id, payload);
      setData({ ...data, results: data.results.map((x) => (x.id === u.id ? updated : x)) });
      toast.success(message);
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  return (
    <div className="stack">
      <h1>Usuarios y roles</h1>
      <p className="muted">
        Administrador: control total. Moderador: revisa reportes, calificaciones y tiendas. Usuario: compra y vende.
        {!me.is_admin && " Solo un administrador puede cambiar roles."}
      </p>
      <div className="toolbar">
        <form onSubmit={(e) => { e.preventDefault(); setPage(1); load(); }} className="row">
          <input type="search" placeholder="Usuario, correo o nombre" value={search} onChange={(e) => setSearch(e.target.value)} />
          <button className="btn btn-dark">Buscar</button>
        </form>
        <select value={role} onChange={(e) => { setRole(e.target.value); setPage(1); }} aria-label="Filtrar por rol">
          <option value="">Todos los roles</option>
          {Object.entries(ROLE_LABELS).map(([v, l]) => (
            <option key={v} value={v}>{l}</option>
          ))}
        </select>
      </div>
      {!data ? (
        <Loader />
      ) : (
        <>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Usuario</th>
                  <th>Rol</th>
                  <th>Verificado</th>
                  <th>Activo</th>
                  <th>Piezas</th>
                  <th>Alta</th>
                </tr>
              </thead>
              <tbody>
                {data.results.map((u) => {
                  const locked = !me.is_admin || u.id === me.id || (u.is_superuser && !me.is_superuser);
                  return (
                    <tr key={u.id} className={u.is_active ? "" : "row-muted"}>
                      <td>
                        <strong>{u.username}</strong>
                        <small className="muted">{u.email}</small>
                      </td>
                      <td>
                        <select value={u.role} disabled={locked} onChange={(e) => update(u, { role: e.target.value }, "Rol actualizado.")} aria-label={`Rol de ${u.username}`}>
                          {Object.entries(ROLE_LABELS).map(([v, l]) => (
                            <option key={v} value={v}>{l}</option>
                          ))}
                        </select>
                      </td>
                      <td>
                        <label className="switch">
                          <input type="checkbox" checked={u.is_verified} disabled={!me.is_admin} onChange={() => update(u, { is_verified: !u.is_verified }, u.is_verified ? "Verificación retirada." : "Usuario verificado.")} />
                          <span aria-hidden="true" />
                          <span className="sr-only">Verificado</span>
                        </label>
                      </td>
                      <td>
                        <label className="switch">
                          <input type="checkbox" checked={u.is_active} disabled={locked} onChange={() => update(u, { is_active: !u.is_active }, u.is_active ? "Cuenta suspendida." : "Cuenta reactivada.")} />
                          <span aria-hidden="true" />
                          <span className="sr-only">Activo</span>
                        </label>
                      </td>
                      <td>{u.parts_count}</td>
                      <td>{formatDate(u.date_joined)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <Pagination page={page} count={data.count} onChange={setPage} />
        </>
      )}
    </div>
  );
}
