import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { storeApi } from "../api/services";
import { EmptyState, Loader, StarRating, VerifiedBadge } from "../components/common";
import MapView from "../components/MapView";
import useMeta from "../utils/useMeta";

/** Directorio de tiendas con mapa (botón "Ver tiendas" del home). */
export default function StoresDirectory() {
  const meta = useMeta();
  const [stores, setStores] = useState(null);
  const [search, setSearch] = useState("");
  const [state, setState] = useState("");
  const [hovered, setHovered] = useState(null);

  const load = () => storeApi.list({ search: search || undefined, state: state || undefined, page_size: 60 }).then((d) => setStores(d.results));
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state]);

  const points = (stores || [])
    .filter((s) => s.map_point)
    .map((s) => ({
      id: s.id,
      ...s.map_point,
      kind: s.is_official ? "official" : "store",
      title: s.name,
      subtitle: s.location ? `${s.location.city}, ${s.location.state} · ${s.parts_count} piezas` : `${s.parts_count} piezas`,
      image: s.logo,
      link: `/tiendas/${s.slug}`,
      active: hovered === s.id,
    }));

  return (
    <div className="container page stores-page">
      <div className="page-head">
        <div>
          <h1>Tiendas y yonkes</h1>
          <p className="muted">Encuentra quién tiene piezas cerca de ti.</p>
        </div>
        <form className="row" onSubmit={(e) => { e.preventDefault(); load(); }}>
          <input type="search" placeholder="Nombre o ciudad" value={search} onChange={(e) => setSearch(e.target.value)} />
          <select value={state} onChange={(e) => setState(e.target.value)} aria-label="Estado">
            <option value="">Todo México</option>
            {meta?.states.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
          <button className="btn btn-dark">Buscar</button>
        </form>
      </div>

      {!stores ? (
        <Loader />
      ) : stores.length === 0 ? (
        <EmptyState icon="fa-store-slash" title="No encontramos tiendas con esos filtros" />
      ) : (
        <div className="split-map">
          <div className="store-directory">
            {stores.map((s) => (
              <Link key={s.id} to={`/tiendas/${s.slug}`} className="directory-card" onMouseEnter={() => setHovered(s.id)} onMouseLeave={() => setHovered(null)}>
                <div className="directory-cover" style={s.banner ? { backgroundImage: `url(${s.banner})` } : undefined} />
                <div className="directory-body">
                  <div className="directory-logo">{s.logo ? <img src={s.logo} alt="" /> : <i className="fa-solid fa-store" aria-hidden="true" />}</div>
                  <div>
                    <strong>
                      {s.name} {(s.is_verified || s.is_official) && <VerifiedBadge official={s.is_official} />}
                    </strong>
                    <small className="muted">
                      <i className="fa-solid fa-location-dot" aria-hidden="true" /> {s.location ? `${s.location.city}, ${s.location.state}` : "Sin ubicación"}
                    </small>
                    <div className="directory-meta">
                      {s.rating_count ? <StarRating value={s.rating_avg} count={s.rating_count} size="sm" /> : <small className="muted">Sin calificaciones</small>}
                      <small>{s.parts_count} piezas</small>
                    </div>
                  </div>
                </div>
              </Link>
            ))}
          </div>
          <div className="sticky-map">
            <MapView points={points} height={560} />
          </div>
        </div>
      )}
    </div>
  );
}
