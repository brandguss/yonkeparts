import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { catalogApi, storeApi } from "../api/services";
import { EmptyState, Loader, Pagination, StarRating, VerifiedBadge } from "../components/common";
import { PartGrid } from "../components/PartCard";
import ReportModal from "../components/ReportModal";
import { useAuth } from "../context/AuthContext";

/** Página pública de una tienda con su catálogo y ofertas. */
export default function StorePage() {
  const { slug } = useParams();
  const { user } = useAuth();
  const [store, setStore] = useState(null);
  const [parts, setParts] = useState(null);
  const [page, setPage] = useState(1);
  const [onlyOffers, setOnlyOffers] = useState(false);
  const [error, setError] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);

  useEffect(() => {
    storeApi.get(slug).then(setStore).catch(() => setError(true));
  }, [slug]);

  useEffect(() => {
    setParts(null);
    catalogApi.parts({ store: slug, page, on_offer: onlyOffers || undefined }).then(setParts);
  }, [slug, page, onlyOffers]);

  if (error) return <div className="container"><EmptyState icon="fa-store-slash" title="Esta tienda no está disponible" /></div>;
  if (!store) return <Loader />;

  return (
    <div className="store-page">
      <header className="store-hero" style={store.banner ? { "--store-banner": `url(${store.banner})` } : undefined}>
        <div className="container store-hero-inner">
          <div className="store-logo">{store.logo ? <img src={store.logo} alt="" /> : <i className="fa-solid fa-store" aria-hidden="true" />}</div>
          <div>
            <h1>
              {store.name} {(store.is_verified || store.is_official) && <VerifiedBadge official={store.is_official} />}
            </h1>
            <p>{store.description}</p>
            <div className="store-facts">
              {store.location && (
                <span>
                  <i className="fa-solid fa-location-dot" aria-hidden="true" /> {store.location.city}, {store.location.state}
                </span>
              )}
              {store.rating.count > 0 && <StarRating value={store.rating.avg} count={store.rating.count} size="sm" />}
              <span>{store.parts_count} piezas</span>
              {store.whatsapp && (
                <a href={`https://wa.me/52${store.whatsapp.replace(/\D/g, "")}`} target="_blank" rel="noreferrer">
                  <i className="fa-brands fa-whatsapp" aria-hidden="true" /> WhatsApp
                </a>
              )}
            </div>
          </div>
          {store.is_owner && (
            <Link to="/panel/tiendas" className="btn btn-light btn-sm">
              Editar tienda
            </Link>
          )}
        </div>
      </header>

      <div className="container section">
        <div className="section-head">
          <div className="tabs">
            <button className={!onlyOffers ? "active" : ""} onClick={() => { setOnlyOffers(false); setPage(1); }}>Todo el catálogo</button>
            <button className={onlyOffers ? "active" : ""} onClick={() => { setOnlyOffers(true); setPage(1); }}>Ofertas</button>
          </div>
          {user && !store.is_owner && (
            <button className="link-btn danger" onClick={() => setReportOpen(true)}>
              <i className="fa-regular fa-flag" aria-hidden="true" /> Reportar tienda
            </button>
          )}
        </div>
        {!parts ? (
          <Loader />
        ) : parts.results.length ? (
          <>
            <PartGrid parts={parts.results} />
            <Pagination page={page} count={parts.count} onChange={setPage} />
          </>
        ) : (
          <EmptyState icon="fa-box-open" title={onlyOffers ? "Esta tienda no tiene ofertas activas" : "Esta tienda aún no publica piezas"} />
        )}
      </div>
      <ReportModal open={reportOpen} onClose={() => setReportOpen(false)} target={{ type: "store", id: store.id, label: "tienda" }} />
    </div>
  );
}
