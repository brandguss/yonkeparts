import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { panelApi } from "../../api/services";
import { Loader, Pagination } from "../../components/common";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { formatDate } from "../../utils/format";

export default function AdminStores() {
  const { user } = useAuth();
  const toast = useToast();
  const [data, setData] = useState(null);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);

  const load = () => panelApi.stores({ search: search || undefined, page }).then(setData);
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page]);

  const toggle = async (store, field) => {
    try {
      const updated = await panelApi.updateStore(store.id, { [field]: !store[field] });
      setData({ ...data, results: data.results.map((s) => (s.id === store.id ? updated : s)) });
      toast.success("Tienda actualizada.");
    } catch (err) {
      toast.error(errorMessage(err));
    }
  };

  const Switch = ({ store, field, label }) => (
    <label className="switch">
      <input type="checkbox" checked={store[field]} disabled={!user.is_admin} onChange={() => toggle(store, field)} />
      <span aria-hidden="true" />
      <span className="sr-only">{label}</span>
    </label>
  );

  return (
    <div className="stack">
      <h1>Tiendas</h1>
      <form className="row" onSubmit={(e) => { e.preventDefault(); setPage(1); load(); }}>
        <input type="search" placeholder="Nombre de la tienda o dueño" value={search} onChange={(e) => setSearch(e.target.value)} />
        <button className="btn btn-dark">Buscar</button>
      </form>
      {!data ? (
        <Loader />
      ) : (
        <>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Tienda</th>
                  <th>Dueño</th>
                  <th>Piezas</th>
                  <th>Verificada</th>
                  <th>Oficial</th>
                  <th>Activa</th>
                  <th>Alta</th>
                </tr>
              </thead>
              <tbody>
                {data.results.map((s) => (
                  <tr key={s.id} className={s.is_active ? "" : "row-muted"}>
                    <td><Link to={`/tiendas/${s.slug}`}>{s.name}</Link></td>
                    <td>{s.owner_username}</td>
                    <td>{s.parts_count}</td>
                    <td><Switch store={s} field="is_verified" label="Verificada" /></td>
                    <td><Switch store={s} field="is_official" label="Oficial" /></td>
                    <td><Switch store={s} field="is_active" label="Activa" /></td>
                    <td>{formatDate(s.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} count={data.count} onChange={setPage} />
        </>
      )}
    </div>
  );
}
