import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { bundleApi, catalogApi, leadApi, reviewApi, storeApi } from "../api/services";
import { BundleGrid } from "../components/BundleCard";
import ContactButtons from "../components/ContactButtons";
import { EmptyState, Loader, Pagination, StarRating } from "../components/common";
import MapView from "../components/MapView";
import { PartGrid } from "../components/PartCard";
import ProfileHeader from "../components/ProfileHeader";
import ReportModal from "../components/ReportModal";
import { FavoriteButton, RatingSummary } from "../components/social";
import { useAuth } from "../context/AuthContext";
import { timeAgo } from "../utils/format";

/** Lista de reseñas de un perfil (tienda o vendedor). */
export function ProfileReviews({ params, rating }) {
  const [reviews, setReviews] = useState(null);
  useEffect(() => {
    reviewApi.listBy({ ...params, page_size: 20 }).then((d) => setReviews(d.results || d));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(params)]);

  return (
    <div className="profile-reviews">
      <RatingSummary rating={rating} />
      {!reviews ? (
        <Loader />
      ) : (
        <ul className="review-list">
          {reviews.map((r) => (
            <li key={r.id}>
              <div className="review-head">
                <strong>{r.author_username}</strong>
                <StarRating value={r.rating} size="sm" />
                {r.verified_purchase && <span className="badge badge-green">Compra verificada</span>}
                <small className="muted">{timeAgo(r.created_at)}</small>
              </div>
              <Link to={`/partes/${r.part}`} className="muted small">
                {r.part_title}
              </Link>
              {r.comment && <p>{r.comment}</p>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** Catálogo paginado de un perfil con pestaña de ofertas. */
export function ProfileCatalog({ filter }) {
  const [parts, setParts] = useState(null);
  const [page, setPage] = useState(1);
  const [onlyOffers, setOnlyOffers] = useState(false);

  useEffect(() => {
    setParts(null);
    catalogApi.parts({ ...filter, page, on_offer: onlyOffers || undefined }).then(setParts);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(filter), page, onlyOffers]);

  return (
    <>
      <div className="chip-toggle">
        <button className={!onlyOffers ? "active" : ""} onClick={() => { setOnlyOffers(false); setPage(1); }}>Todo</button>
        <button className={onlyOffers ? "active" : ""} onClick={() => { setOnlyOffers(true); setPage(1); }}>
          <i className="fa-solid fa-tag" aria-hidden="true" /> Ofertas
        </button>
      </div>
      {!parts ? (
        <Loader />
      ) : parts.results.length ? (
        <>
          <PartGrid parts={parts.results} />
          <Pagination page={page} count={parts.count} onChange={setPage} />
        </>
      ) : (
        <EmptyState icon="fa-box-open" title={onlyOffers ? "No hay ofertas activas" : "Aún no hay piezas publicadas"} />
      )}
    </>
  );
}

function StoreBundles({ slug }) {
  const [bundles, setBundles] = useState(null);
  useEffect(() => {
    bundleApi.list({ store: slug }).then(setBundles);
  }, [slug]);
  if (!bundles) return <Loader />;
  return bundles.length ? (
    <BundleGrid bundles={bundles} />
  ) : (
    <EmptyState icon="fa-boxes-packing" title="Esta tienda aún no tiene paquetes" />
  );
}

export default function StorePage() {
  const { slug } = useParams();
  const { user } = useAuth();
  const [store, setStore] = useState(null);
  const [tab, setTab] = useState("catalogo");
  const [error, setError] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);

  useEffect(() => {
    setStore(null);
    storeApi
      .get(slug)
      .then((s) => {
        setStore(s);
        if (!s.is_owner) leadApi.track("vista", { store: s.slug });
      })
      .catch(() => setError(true));
  }, [slug]);

  if (error) return <div className="container"><EmptyState icon="fa-store-slash" title="Esta tienda no está disponible" /></div>;
  if (!store) return <Loader />;

  const location = store.location ? `${store.location.neighborhood ? store.location.neighborhood + ", " : ""}${store.location.city}, ${store.location.state}` : null;

  return (
    <div className="profile-page">
      <ProfileHeader
        cover={store.banner}
        avatar={store.logo}
        name={store.name}
        verified={store.is_verified}
        official={store.is_official}
        planBadge={store.plan_badge}
        subtitle={store.description}
        rating={store.rating}
        since={store.created_at}
        stats={[
          [store.parts_count, "piezas"],
          [store.sales_completed, "ventas entregadas"],
          [store.favorites_count, "seguidores"],
        ]}
        actions={
          store.is_owner ? (
            <Link to="/panel/tiendas" className="btn btn-dark">
              <i className="fa-solid fa-pen" aria-hidden="true" /> Editar tienda
            </Link>
          ) : (
            <>
              <ContactButtons
                target={{ store: store.slug }}
                whatsapp={store.whatsapp_link}
                phone={store.phone}
                whatsappLabel="Escribir por WhatsApp"
              />
              <FavoriteButton store={store.slug} initial={store.is_favorite} />
            </>
          )
        }
      />

      <div className="container">
        {store.champions?.length > 0 && (
          <section className="champions" aria-labelledby="champions-title">
            <h2 id="champions-title">
              <i className="fa-solid fa-medal" aria-hidden="true" /> Nuestro equipo
            </h2>
            <ul>
              {store.champions.map((c) => (
                <li key={c.id}>
                  <Link to={`/vendedores/${c.username}`} className="champion">
                    <span className="avatar-sm">{c.avatar ? <img src={c.avatar} alt="" /> : <span>{c.name[0].toUpperCase()}</span>}</span>
                    <span>
                      <strong>{c.name}</strong>
                      <small>
                        {c.title}
                        {c.specialty && ` · ${c.specialty}`}
                      </small>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        )}
        <nav className="tabs profile-tabs" role="tablist">
          {[
            ["catalogo", "Catálogo", "fa-boxes-stacked"],
            ["paquetes", "Paquetes", "fa-boxes-packing"],
            ["resenas", `Calificaciones (${store.rating.count})`, "fa-star"],
            ["ubicacion", "Ubicación", "fa-location-dot"],
          ].map(([key, label, icon]) => (
            <button key={key} role="tab" aria-selected={tab === key} className={tab === key ? "active" : ""} onClick={() => setTab(key)}>
              <i className={`fa-solid ${icon}`} aria-hidden="true" /> {label}
            </button>
          ))}
        </nav>

        <div className="tab-panel" key={tab}>
          {tab === "catalogo" && <ProfileCatalog filter={{ store: store.slug }} />}
          {tab === "paquetes" && <StoreBundles slug={store.slug} />}
          {tab === "resenas" && <ProfileReviews params={{ store: store.slug }} rating={store.rating} />}
          {tab === "ubicacion" && (
            <div className="location-panel">
              <MapView
                height={420}
                points={store.map_point ? [{ id: store.id, ...store.map_point, kind: store.is_official ? "official" : "store", title: store.name, subtitle: location, image: store.logo }] : []}
              />
              <div className="location-info">
                <h3>{store.name}</h3>
                <p>{location || "Esta tienda no ha indicado su ubicación."}</p>
                <ContactButtons
                  target={{ store: store.slug }}
                  phone={store.phone}
                  directions={store.map_point ? `https://www.google.com/maps/dir/?api=1&destination=${store.map_point.lat},${store.map_point.lng}` : null}
                  layout="column"
                />
                <Link to={`/vendedores/${store.owner.username}`} className="link">
                  Ver perfil del dueño
                </Link>
              </div>
            </div>
          )}
        </div>

        {user && !store.is_owner && (
          <button className="link-btn danger report-link" onClick={() => setReportOpen(true)}>
            <i className="fa-regular fa-flag" aria-hidden="true" /> Reportar tienda
          </button>
        )}
      </div>
      <ReportModal open={reportOpen} onClose={() => setReportOpen(false)} target={{ type: "store", id: store.id, label: "tienda" }} />
    </div>
  );
}
