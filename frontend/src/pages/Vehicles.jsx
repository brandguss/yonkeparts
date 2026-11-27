/** Clasificados de autos: listado con filtros y página de detalle. */
import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { vehicleApi } from "../api/services";
import { EmptyState, Loader, Pagination, SkeletonGrid, StatusBadge, VerifiedBadge } from "../components/common";
import MapView from "../components/MapView";
import ReportModal from "../components/ReportModal";
import { WhatsAppButton } from "../components/social";
import { useAuth } from "../context/AuthContext";
import { formatDate, formatMoney, timeAgo } from "../utils/format";
import useMeta from "../utils/useMeta";

const km = (n) => (n || n === 0 ? `${new Intl.NumberFormat("es-MX").format(n)} km` : null);

export function VehicleCard({ v }) {
  return (
    <Link to={`/autos/${v.id}`} className="part-tag vehicle-card">
      <div className="part-tag-photo">
        {v.main_image ? <img src={v.main_image} alt={v.title} loading="lazy" /> : <div className="photo-placeholder" aria-hidden="true"><i className="fa-solid fa-car-side" /></div>}
        <span className={`condition-chip vcond-${v.condition}`}>{v.condition_label}</span>
      </div>
      <div className="part-tag-body">
        <span className="part-tag-hole" aria-hidden="true" />
        <h3 className="vehicle-title">{v.title}</h3>
        <p className="vehicle-specs">{[km(v.mileage_km), v.transmission_label].filter(Boolean).join(" · ")}</p>
        <div className="part-price">
          <strong>{formatMoney(v.price)}</strong>
          {v.negotiable && <small className="muted">negociable</small>}
        </div>
        <div className="part-meta">
          <span>
            <i className="fa-solid fa-location-dot" aria-hidden="true" /> {v.location_city || "Sin ubicación"}
          </span>
          <span>{timeAgo(v.created_at)}</span>
        </div>
        {v.store && (
          <div className="part-store">
            <i className="fa-solid fa-store" aria-hidden="true" /> {v.store.name}
            {(v.store.is_verified || v.store.is_official) && <VerifiedBadge official={v.store.is_official} />}
          </div>
        )}
      </div>
    </Link>
  );
}

export function VehicleGrid({ items }) {
  return (
    <div className="part-grid">
      {items.map((v, i) => (
        <div key={v.id} className="grid-item" style={{ "--i": Math.min(i, 11) }}>
          <VehicleCard v={v} />
        </div>
      ))}
    </div>
  );
}

const FILTERS = ["q", "make", "model", "year_min", "year_max", "condition", "transmission", "body_type", "state", "price_max", "ordering"];

export default function VehiclesPage() {
  const meta = useMeta();
  const [vmeta, setVmeta] = useState(null);
  const [params, setParams] = useSearchParams();
  const [data, setData] = useState(null);
  const [draft, setDraft] = useState({});
  const page = Number(params.get("page") || 1);

  useEffect(() => {
    vehicleApi.meta().then(setVmeta);
  }, []);
  useEffect(() => {
    setDraft(Object.fromEntries(FILTERS.map((k) => [k, params.get(k) || ""])));
    setData(null);
    vehicleApi.list(Object.fromEntries([...params.entries()].filter(([, v]) => v))).then(setData);
  }, [params]);

  const set = (k) => (e) => setDraft({ ...draft, [k]: e.target.value });
  const apply = (e) => {
    e?.preventDefault();
    setParams(Object.fromEntries(Object.entries(draft).filter(([, v]) => v)));
  };

  return (
    <div className="container page stack">
      <div className="vehicles-banner">
        <div>
          <h1>Autos en venta</h1>
          <p>Funcionales, siniestrados o para desarme. Contacta directo al vendedor: el trato lo cierran ustedes.</p>
        </div>
        <Link to="/panel/autos/publicar" className="btn btn-accent">
          <i className="fa-solid fa-plus" aria-hidden="true" /> Anunciar mi auto
        </Link>
      </div>

      <form className="vehicle-filters" onSubmit={apply}>
        <input placeholder="Buscar (modelo, versión…)" value={draft.q || ""} onChange={set("q")} aria-label="Buscar" />
        <select value={draft.make || ""} onChange={set("make")} aria-label="Marca">
          <option value="">Marca</option>
          {meta?.makes.map((m) => (
            <option key={m.id} value={m.slug}>
              {m.name}
            </option>
          ))}
        </select>
        <select value={draft.condition || ""} onChange={set("condition")} aria-label="Condición">
          <option value="">Condición</option>
          {vmeta?.conditions.map((c) => (
            <option key={c.value} value={c.value}>
              {c.label}
            </option>
          ))}
        </select>
        <select value={draft.body_type || ""} onChange={set("body_type")} aria-label="Carrocería">
          <option value="">Carrocería</option>
          {vmeta?.bodies.map((c) => (
            <option key={c.value} value={c.value}>
              {c.label}
            </option>
          ))}
        </select>
        <select value={draft.year_min || ""} onChange={set("year_min")} aria-label="Año desde">
          <option value="">Año desde</option>
          {meta?.years.map((y) => (
            <option key={y}>{y}</option>
          ))}
        </select>
        <select value={draft.state || ""} onChange={set("state")} aria-label="Estado">
          <option value="">Todo México</option>
          {meta?.states.map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
        <input type="number" min="0" placeholder="Precio máx." value={draft.price_max || ""} onChange={set("price_max")} aria-label="Precio máximo" />
        <select value={draft.ordering || ""} onChange={set("ordering")} aria-label="Ordenar">
          <option value="">Más recientes</option>
          <option value="price">Precio: menor a mayor</option>
          <option value="-price">Precio: mayor a menor</option>
          <option value="-year">Más nuevos</option>
          <option value="mileage_km">Menos kilómetros</option>
        </select>
        <button className="btn btn-dark">Buscar</button>
      </form>

      {!data ? (
        <SkeletonGrid count={8} />
      ) : data.results.length === 0 ? (
        <EmptyState icon="fa-car-side" title="No hay autos con esos filtros" />
      ) : (
        <>
          <p className="muted">{data.count} auto{data.count !== 1 && "s"}</p>
          <VehicleGrid items={data.results} />
          <Pagination page={page} count={data.count} onChange={(p) => setParams({ ...Object.fromEntries(params), page: String(p) })} />
        </>
      )}
    </div>
  );
}

export function VehicleDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const [v, setV] = useState(null);
  const [photo, setPhoto] = useState(0);
  const [error, setError] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);

  useEffect(() => {
    setV(null);
    vehicleApi.get(id).then(setV).catch(() => setError(true));
  }, [id]);

  if (error) return <div className="container"><EmptyState icon="fa-car-burst" title="Este anuncio ya no está disponible" action={<Link to="/autos" className="btn btn-dark">Ver otros autos</Link>} /></div>;
  if (!v) return <Loader />;

  const specs = [
    ["Marca", v.make.name],
    ["Modelo", v.model],
    ["Año", v.year],
    ["Versión", v.version],
    ["Kilometraje", km(v.mileage_km)],
    ["Transmisión", v.transmission_label],
    ["Combustible", v.fuel_label],
    ["Carrocería", v.body_type_label],
    ["Color", v.color],
    ["Condición", v.condition_label],
    ["Documentación", v.documents_label],
  ].filter(([, val]) => val);

  return (
    <div className="container part-detail">
      <nav className="breadcrumb" aria-label="Ruta">
        <Link to="/autos">Autos en venta</Link>
        <i className="fa-solid fa-chevron-right" aria-hidden="true" />
        <Link to={`/autos?make=${v.make.slug}`}>{v.make.name}</Link>
      </nav>
      <div className="part-detail-grid">
        <div className="gallery">
          <div className="gallery-main">
            {v.images[photo] ? <img src={v.images[photo].image} alt={v.title} /> : <div className="photo-placeholder big" aria-hidden="true"><i className="fa-solid fa-car-side" /></div>}
          </div>
          {v.images.length > 1 && (
            <div className="gallery-thumbs">
              {v.images.map((img, i) => (
                <button key={img.id} className={i === photo ? "active" : ""} onClick={() => setPhoto(i)} aria-label={`Foto ${i + 1}`}>
                  <img src={img.image} alt="" />
                </button>
              ))}
            </div>
          )}
        </div>
        <div className="part-info">
          <p className="part-fitment big">{v.condition_label}</p>
          <h1>{v.title}</h1>
          <div className="part-info-meta">
            <StatusBadge status={v.status} label={v.status_label} />
            <span className="muted">Publicado {timeAgo(v.created_at)}</span>
            <span className="muted">
              <i className="fa-regular fa-eye" aria-hidden="true" /> {v.views_count}
            </span>
          </div>
          <div className="price-block">
            <strong>{formatMoney(v.price)}</strong>
            {v.negotiable && <span className="badge badge-teal">Negociable</span>}
          </div>
          {v.is_owner ? (
            <div className="owner-box">
              <p>Este anuncio es tuyo.</p>
              <Link to={`/panel/autos/${v.id}/editar`} className="btn btn-dark">
                <i className="fa-solid fa-pen" aria-hidden="true" /> Editar anuncio
              </Link>
            </div>
          ) : (
            <div className="seller-actions-row">
              <WhatsAppButton href={v.whatsapp_link} label="Contactar por WhatsApp" />
              {v.phone && (
                <a className="btn btn-ghost" href={`tel:${v.phone}`}>
                  <i className="fa-solid fa-phone" aria-hidden="true" /> Llamar
                </a>
              )}
              {!v.whatsapp_link && !v.phone && <p className="muted">El vendedor no dejó datos de contacto públicos.</p>}
            </div>
          )}
          <div className="legal-summary warning">
            <i className="fa-solid fa-shield-halved" aria-hidden="true" />
            <p>
              YonkeParts solo publica el anuncio: no cobra ni garantiza la compraventa. Revisa el auto en persona, consulta su situación en el
              REPUVE, verifica factura e identificación y no entregues anticipos sin verlo.
            </p>
          </div>
          <div className="seller-card">
            {v.store ? (
              <Link to={`/tiendas/${v.store.slug}`} className="seller-name">
                <i className="fa-solid fa-store" aria-hidden="true" /> {v.store.name}
              </Link>
            ) : (
              <Link to={`/vendedores/${v.seller.username}`} className="seller-name">
                <i className="fa-solid fa-user" aria-hidden="true" /> {v.seller.first_name || v.seller.username}
              </Link>
            )}
            {(v.store?.is_verified || v.store?.is_official || v.seller.is_verified) && <VerifiedBadge official={v.store?.is_official} />}
            <small className="muted">En YonkeParts desde {formatDate(v.seller.date_joined)}</small>
          </div>
          {user && !v.is_owner && (
            <button className="link-btn danger" onClick={() => setReportOpen(true)}>
              <i className="fa-regular fa-flag" aria-hidden="true" /> Reportar este anuncio
            </button>
          )}
        </div>
      </div>
      <section className="part-specs">
        <h2>Ficha del auto</h2>
        <dl className="spec-list">
          {specs.map(([label, value]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
        {v.description && (
          <div className="description">
            <h3>Descripción</h3>
            <p>{v.description}</p>
          </div>
        )}
      </section>
      <section className="part-location">
        <h2>Dónde se puede ver</h2>
        {v.map_point ? (
          <MapView height={320} points={[{ id: v.id, ...v.map_point, kind: v.store ? "store" : "part", title: v.title, subtitle: v.location_city }]} />
        ) : (
          <p className="muted">{v.location ? `${v.location.city}, ${v.location.state}` : "Sin ubicación en el mapa."}</p>
        )}
      </section>
      {v.condition === "para_piezas" && (
        <section className="part-location">
          <Link to={`/buscar?make=${v.make.slug}&model=${encodeURIComponent(v.model)}&year=${v.year}`} className="btn btn-ghost">
            <i className="fa-solid fa-gears" aria-hidden="true" /> Ver piezas sueltas de {v.make.name} {v.model} {v.year}
          </Link>
        </section>
      )}
      <ReportModal open={reportOpen} onClose={() => setReportOpen(false)} target={{ type: "vehicle", id: v.id, label: "anuncio" }} />
    </div>
  );
}
