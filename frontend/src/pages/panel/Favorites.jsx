import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { socialApi } from "../../api/services";
import { EmptyState, Loader, StarRating, VerifiedBadge } from "../../components/common";
import { FavoriteButton, PlanBadge } from "../../components/social";

/** Tiendas y vendedores que el usuario sigue. */
export default function Favorites() {
  const [data, setData] = useState(null);
  const load = () => socialApi.favorites().then(setData);
  useEffect(() => {
    load();
  }, []);

  if (!data) return <Loader />;
  const empty = !data.stores.length && !data.sellers.length;

  return (
    <div className="stack">
      <h1>Mis favoritos</h1>
      {empty ? (
        <EmptyState icon="fa-heart" title="Aún no sigues a nadie" action={<Link to="/tiendas" className="btn btn-dark">Explorar tiendas</Link>}>
          Toca el corazón en una tienda o vendedor para tenerlos a la mano.
        </EmptyState>
      ) : (
        <>
          {data.stores.length > 0 && (
            <section className="stack">
              <h2>Tiendas</h2>
              <div className="fav-grid">
                {data.stores.map((s) => (
                  <article key={s.id} className="fav-card">
                    <Link to={`/tiendas/${s.slug}`} className="fav-main">
                      <span className="fav-avatar">{s.logo ? <img src={s.logo} alt="" /> : <i className="fa-solid fa-store" aria-hidden="true" />}</span>
                      <span>
                        <strong>
                          {s.name} {(s.is_verified || s.is_official) && <VerifiedBadge official={s.is_official} />}
                        </strong>
                        <small className="muted">
                          {s.location ? `${s.location.city}, ${s.location.state}` : "Sin ubicación"} · {s.parts_count} piezas
                        </small>
                        {s.rating_count > 0 && <StarRating value={s.rating_avg} count={s.rating_count} size="sm" />}
                      </span>
                    </Link>
                    <FavoriteButton store={s.slug} initial compact onChange={(fav) => !fav && load()} />
                  </article>
                ))}
              </div>
            </section>
          )}
          {data.sellers.length > 0 && (
            <section className="stack">
              <h2>Vendedores</h2>
              <div className="fav-grid">
                {data.sellers.map((u) => (
                  <article key={u.id} className="fav-card">
                    <Link to={`/vendedores/${u.username}`} className="fav-main">
                      <span className="fav-avatar round">{u.avatar ? <img src={u.avatar} alt="" /> : <i className="fa-solid fa-user" aria-hidden="true" />}</span>
                      <span>
                        <strong>
                          {u.first_name || u.username} {u.is_verified && <VerifiedBadge />} <PlanBadge name={u.plan_badge} />
                        </strong>
                        <small className="muted">
                          @{u.username} · {u.parts_count} piezas
                        </small>
                        {u.rating.count > 0 && <StarRating value={u.rating.avg} count={u.rating.count} size="sm" />}
                      </span>
                    </Link>
                    <FavoriteButton seller={u.username} initial compact onChange={(fav) => !fav && load()} />
                  </article>
                ))}
              </div>
            </section>
          )}
        </>
      )}
    </div>
  );
}
