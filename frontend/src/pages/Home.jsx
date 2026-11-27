import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { addressApi, catalogApi, leadApi } from "../api/services";
import { useAuth } from "../context/AuthContext";
import { EmptyState, SkeletonGrid, VerifiedBadge } from "../components/common";
import { PartGrid } from "../components/PartCard";
import useMeta from "../utils/useMeta";
import { VehiclePicker } from "../components/garage";
import { VehicleGrid } from "./Vehicles";

/** Buscador en forma de frase: "Busco ___ para un ___ ___ año ___". */
function VehicleSearch() {
  const meta = useMeta();
  const navigate = useNavigate();
  const [form, setForm] = useState({ q: "", make: "", model: "", year: "" });
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  const pickVehicle = (p) => {
    if (!p) return setForm({ ...form, make: "", model: "", year: "" });
    navigate(`/buscar?${new URLSearchParams({ ...(form.q ? { q: form.q } : {}), ...p })}`);
  };

  const submit = (e) => {
    e.preventDefault();
    const params = new URLSearchParams(Object.entries(form).filter(([, v]) => v));
    navigate(`/buscar?${params}`);
  };

  return (
    <form className="sentence-search" onSubmit={submit}>
      <span>Busco</span>
      <input placeholder="una marcha, un faro…" value={form.q} onChange={set("q")} aria-label="Pieza" />
      <span>para un</span>
      <select value={form.make} onChange={set("make")} aria-label="Marca">
        <option value="">cualquier marca</option>
        {meta?.makes.map((m) => (
          <option key={m.id} value={m.slug}>
            {m.name}
          </option>
        ))}
      </select>
      <input placeholder="modelo" value={form.model} onChange={set("model")} aria-label="Modelo" className="short" />
      <select value={form.year} onChange={set("year")} aria-label="Año" className="short">
        <option value="">año</option>
        {meta?.years.map((y) => (
          <option key={y} value={y}>
            {y}
          </option>
        ))}
      </select>
      <button className="btn btn-accent">
        <i className="fa-solid fa-magnifying-glass" aria-hidden="true" /> Buscar
      </button>
      <VehiclePicker onPick={pickVehicle} variant="on-dark" />
    </form>
  );
}

function Hero({ banner }) {
  const isExternal = banner?.link_url?.startsWith("http");
  return (
    <section className="hero" style={banner?.image ? { "--hero-img": `url(${banner.image})` } : undefined}>
      <div className="container hero-inner">
        <h1>{banner?.title || "¿Qué le falta a tu carro?"}</h1>
        <p className="hero-sub">
          {banner?.subtitle || "Piezas nuevas y usadas de yonkes y tiendas cerca de ti. Contacta directo por WhatsApp o paga protegido y recoge con QR."}
        </p>
        {banner?.link_url &&
          (isExternal ? (
            <a href={banner.link_url} className="btn btn-light" target="_blank" rel="noreferrer" onClick={() => leadApi.bannerClick(banner.id)}>
              {banner.cta_text || "Ver más"}
            </a>
          ) : (
            <Link to={banner.link_url} className="btn btn-light" onClick={() => leadApi.bannerClick(banner.id)}>
              {banner.cta_text || "Ver más"}
            </Link>
          ))}
        <VehicleSearch />
        <div className="hero-links">
          <Link to="/tiendas" className="btn btn-outline-light">
            <i className="fa-solid fa-map-location-dot" aria-hidden="true" /> Ver tiendas en el mapa
          </Link>
          <Link to="/buscar?vista=mapa" className="btn btn-outline-light">
            <i className="fa-solid fa-location-crosshairs" aria-hidden="true" /> Piezas cerca de mí
          </Link>
        </div>
      </div>
    </section>
  );
}

export default function Home() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    // Publicidad por ciudad: se usa la primera dirección guardada del usuario (si tiene)
    const zone = user ? addressApi.list().then((list) => list[0] || {}).catch(() => ({})) : Promise.resolve({});
    zone
      .then((a) => catalogApi.home(a.city ? { state: a.state, city: a.city } : undefined))
      .then(setData)
      .catch(() => setError(true));
  }, [user?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (error)
    return (
      <div className="container">
        <EmptyState icon="fa-plug-circle-xmark" title="No pudimos cargar el catálogo">
          Revisa que el servidor esté encendido y recarga la página.
        </EmptyState>
      </div>
    );
  if (!data)
    return (
      <div className="container section">
        <SkeletonGrid />
      </div>
    );

  const [mainBanner, ...otherBanners] = data.banners;

  return (
    <>
      <Hero banner={mainBanner} />

      <section className="container category-strip" aria-label="Categorías">
        {data.categories.map((c) => (
          <Link key={c.id} to={`/buscar?category=${c.slug}`} className="category-chip">
            <i className={`fa-solid ${c.icon}`} aria-hidden="true" />
            {c.name}
          </Link>
        ))}
      </section>

      {data.featured.length > 0 && (
        <section className="container section">
          <div className="section-head">
            <h2>Destacados</h2>
            <Link to="/buscar?on_offer=true" className="link">
              Ver todas las ofertas
            </Link>
          </div>
          <PartGrid parts={data.featured} />
        </section>
      )}

      {otherBanners.length > 0 && (
        <section className="container promo-row">
          {otherBanners.map((b) => (
            <Link key={b.id} to={b.link_url || "/buscar"} onClick={() => leadApi.bannerClick(b.id)} className="promo-card" style={b.image ? { backgroundImage: `url(${b.image})` } : undefined}>
              <strong>{b.title}</strong>
              {b.subtitle && <span>{b.subtitle}</span>}
            </Link>
          ))}
        </section>
      )}

      <section className="container section">
        <div className="section-head">
          <h2>Recién publicadas</h2>
          <Link to="/buscar" className="link">
            Ver catálogo completo
          </Link>
        </div>
        {data.latest.length ? (
          <PartGrid parts={data.latest} />
        ) : (
          <EmptyState icon="fa-car-burst" title="Todavía no hay piezas publicadas" action={<Link to="/panel/publicar" className="btn btn-accent">Publicar la primera pieza</Link>} />
        )}
      </section>

      {data.offers.length > 0 && (
        <section className="container section">
          <div className="section-head">
            <h2>Más ofertas</h2>
          </div>
          <PartGrid parts={data.offers} />
        </section>
      )}

      {data.vehicles?.length > 0 && (
        <section className="container section">
          <div className="section-head">
            <h2>Autos en venta</h2>
            <Link to="/autos" className="link">
              Ver todos los autos
            </Link>
          </div>
          <VehicleGrid items={data.vehicles} />
        </section>
      )}

      {data.official_stores.length > 0 && (
        <section className="container section">
          <div className="section-head">
            <h2>Tiendas oficiales</h2>
            <Link to="/tiendas" className="link">
              Ver todas las tiendas en el mapa
            </Link>
          </div>
          <div className="store-row">
            {data.official_stores.map((s) => (
              <Link key={s.id} to={`/tiendas/${s.slug}`} className="store-pill">
                {s.logo ? <img src={s.logo} alt="" /> : <i className="fa-solid fa-store" aria-hidden="true" />}
                <span>{s.name}</span>
                <VerifiedBadge official />
              </Link>
            ))}
          </div>
        </section>
      )}

      <section className="sell-band">
        <div className="container sell-band-inner">
          <div>
            <h2>¿Tienes piezas paradas en el patio?</h2>
            <p>Publícalas en tres pasos. Tú decides si van a tu nombre o a una de tus tiendas.</p>
          </div>
          <div className="row">
            <Link to="/panel/publicar" className="btn btn-accent btn-lg">
              Publicar una pieza
            </Link>
            <Link to="/vender" className="btn btn-outline-light btn-lg">
              Ver planes
            </Link>
          </div>
        </div>
      </section>
    </>
  );
}
