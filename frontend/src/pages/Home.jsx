import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { adApi, addressApi, catalogApi, leadApi } from "../api/services";
import { SponsoredCard } from "../components/ads";
import { useAuth } from "../context/AuthContext";
import { EmptyState, SkeletonGrid, VerifiedBadge } from "../components/common";
import { PartGrid } from "../components/PartCard";
import { BundleGrid } from "../components/BundleCard";
import { VehiclePicker } from "../components/garage";
import { VehicleGrid } from "./Vehicles";
import { trackImpression, useInView, VIEW_DWELL_MS } from "../utils/impressions";
import { formatMoney } from "../utils/format";

// Mensajes propios cuando no hay publicidad contratada (o para completar el carrusel)
const HOUSE_SLIDES = [
  {
    id: "house-1",
    title: "¿Qué le falta a tu carro?",
    subtitle: "Piezas nuevas y usadas de yonkes y tiendas cerca de ti. Pregunta directo por WhatsApp o paga protegido y recoge con QR.",
    cta_text: "Ver piezas cerca de mí",
    link_url: "/buscar?vista=mapa",
    house: true,
  },
  {
    id: "house-2",
    title: "Vende tus piezas sin comisión",
    subtitle: "Publica gratis y recibe a tus clientes en tu WhatsApp. Lo que vendes es tuyo completo.",
    cta_text: "Empezar a vender",
    link_url: "/vender",
    house: true,
  },
];

const SLIDE_MS = 6500;

/** Carrusel de banners: publicidad por ciudad primero, nacional después y mensajes propios al final. */
function AdCarousel({ banners }) {
  const slides = useMemo(
    () => (banners.length >= 2 ? banners : [...banners, ...HOUSE_SLIDES].slice(0, Math.max(2, banners.length))),
    [banners]
  );
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const touchX = useRef(null);
  const box = useRef(null);
  const inView = useInView(box);
  const count = slides.length;
  const go = useCallback((i) => setIndex(((i % count) + count) % count), [count]);

  // Vista real: el banner activo estuvo al menos 1 s en pantalla
  useEffect(() => {
    if (!inView || !slides[index]) return undefined;
    const t = setTimeout(() => trackImpression(slides[index]), VIEW_DWELL_MS);
    return () => clearTimeout(t);
  }, [index, inView, slides]);

  useEffect(() => {
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (paused || reduce || count < 2) return undefined;
    const timer = setTimeout(() => go(index + 1), SLIDE_MS);
    return () => clearTimeout(timer);
  }, [index, paused, count, go]);

  return (
    <section
      ref={box}
      className="ad-carousel"
      aria-roledescription="carrusel"
      aria-label="Promociones"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
      onTouchStart={(e) => (touchX.current = e.touches[0].clientX)}
      onTouchEnd={(e) => {
        if (touchX.current === null) return;
        const dx = e.changedTouches[0].clientX - touchX.current;
        if (Math.abs(dx) > 40) go(index + (dx < 0 ? 1 : -1));
        touchX.current = null;
      }}
    >
      <div className="ad-track" style={{ transform: `translateX(-${index * 100}%)` }}>
        {slides.map((b, i) => {
          const external = b.link_url?.startsWith("http");
          const cta = b.link_url && (
            <span className="btn btn-accent btn-lg ad-cta">
              {b.cta_text || "Ver más"} <i className="fa-solid fa-chevron-right" aria-hidden="true" />
            </span>
          );
          const body = (
            <>
              <div className="ad-text">
                {b.advertiser && <span className="ad-label">Anuncio · {b.advertiser}</span>}
                <h2 className="ad-title">{b.title}</h2>
                {b.subtitle && <p className="ad-sub">{b.subtitle}</p>}
                {cta}
              </div>
            </>
          );
          const props = {
            className: `ad-slide ${b.image ? "has-image" : "no-image"} ${b.house ? "house" : ""}`,
            style: b.image ? { "--ad-img": `url(${b.image})` } : undefined,
            "aria-hidden": i !== index,
            tabIndex: i === index ? 0 : -1,
            onClick: () => (b.ad_id ? adApi.click(b.ad_id) : !b.house && leadApi.bannerClick(b.id)),
          };
          if (!b.link_url) return <div key={b.id} {...props}>{body}</div>;
          return external ? (
            <a key={b.id} href={b.link_url} target="_blank" rel="noreferrer" {...props}>
              {body}
            </a>
          ) : (
            <Link key={b.id} to={b.link_url} {...props}>
              {body}
            </Link>
          );
        })}
      </div>
      {count > 1 && (
        <>
          <button type="button" className="ad-arrow prev" onClick={() => go(index - 1)} aria-label="Anterior">
            <i className="fa-solid fa-chevron-left" aria-hidden="true" />
          </button>
          <button type="button" className="ad-arrow next" onClick={() => go(index + 1)} aria-label="Siguiente">
            <i className="fa-solid fa-chevron-right" aria-hidden="true" />
          </button>
          <div className="ad-dots" role="tablist" aria-label="Elegir promoción">
            {slides.map((b, i) => (
              <button
                key={b.id}
                type="button"
                role="tab"
                aria-selected={i === index}
                aria-label={`Promoción ${i + 1}: ${b.title}`}
                className={i === index ? "active" : ""}
                onClick={() => go(i)}
              >
                {i === index && !paused && <span className="ad-progress" style={{ animationDuration: `${SLIDE_MS}ms` }} />}
              </button>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

/** Fila de cuadros patrocinados de la ciudad; si hay lugares libres, invita a anunciarse. */
function SponsoredRow({ ads, priceFrom }) {
  const { user } = useAuth();
  const box = useRef(null);
  const inView = useInView(box, 0.4);

  // Vista real: la fila de cuadros estuvo al menos 1 s en pantalla
  useEffect(() => {
    if (!inView || !ads.length) return undefined;
    const t = setTimeout(() => ads.forEach(trackImpression), VIEW_DWELL_MS);
    return () => clearTimeout(t);
  }, [inView, ads]);

  if (!ads.length && !user) return null;
  return (
    <section ref={box} className="container section sponsored-row" aria-label="Anuncios">
      <div className="section-head">
        <h2>{ads.length ? "Te puede interesar" : "Anuncia tu yonke aquí"}</h2>
        <Link to="/panel/anunciarme" className="link">
          {ads.length || !priceFrom ? "Anúnciate aquí" : `Desde ${formatMoney(priceFrom)} por semana`}
        </Link>
      </div>
      <div className="sponsored-grid">
        {ads.map((ad) => (
          <SponsoredCard key={ad.id} ad={ad} />
        ))}
        {ads.length < 3 && user && (
          <Link to="/panel/anunciarme" className="sponsored-card sponsored-empty">
            <i className="fa-solid fa-bullhorn" aria-hidden="true" />
            <strong>Tu anuncio aquí</strong>
            <span>Lo ve la gente de tu ciudad que busca piezas. Por semana, sin contratos.</span>
          </Link>
        )}
      </div>
    </section>
  );
}

/** Barra de accesos rápidos: lo que más se usa, a un toque. */
function readZone() {
  try {
    return JSON.parse(localStorage.getItem("yp_zone") || "null");
  } catch {
    return null;
  }
}

function QuickBar({ zone, cities, onZone }) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const items = [
    ["/buscar?vista=mapa", "fa-map-location-dot", "Ver mapa", "Piezas cerca de ti"],
    ["/tiendas", "fa-store", "Tiendas", "Yonkes de tu zona"],
    ["/buscar?on_offer=true", "fa-tags", "Ofertas", "Precios rebajados"],
    ["/autos", "fa-car-side", "Autos", "En venta o para piezas"],
    [user ? "/panel/garage" : "/login", "fa-warehouse", "Mi garage", "Busca para tu carro"],
    ["/panel/publicar", "fa-plus", "Vender", "Publica gratis"],
  ];
  return (
    <section className="container quick-section" aria-label="Accesos rápidos">
      <nav className="quick-bar">
        {items.map(([to, icon, label, hint]) => (
          <Link key={label} to={to} className={`quick-item ${label === "Vender" ? "sell" : ""}`}>
            <span className="quick-icon">
              <i className={`fa-solid ${icon}`} aria-hidden="true" />
            </span>
            <span className="quick-text">
              <strong>{label}</strong>
              <small>{hint}</small>
            </span>
          </Link>
        ))}
      </nav>
      <div className="quick-extras">
        {cities.length > 0 && (
          <label className="zone-picker">
            <i className="fa-solid fa-location-dot" aria-hidden="true" />
            <span>Ofertas de</span>
            <select value={zone ? JSON.stringify({ state: zone.state, city: zone.city }) : ""} onChange={(e) => onZone(e.target.value)} aria-label="Tu ciudad">
              <option value="">Todo México</option>
              {cities.map((c) => (
                <option key={c.city} value={JSON.stringify(c)}>
                  {c.city}
                </option>
              ))}
            </select>
          </label>
        )}
        {/* Con autos guardados: buscar para cada uno con un toque */}
        <VehiclePicker onPick={(params) => params && navigate(`/buscar?${new URLSearchParams(params)}`)} />
      </div>
    </section>
  );
}

export default function Home() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState(false);

  const [zone, setZone] = useState(() => readZone());

  useEffect(() => {
    // Ciudad para la publicidad: la que eligió en este dispositivo; si no, su primera dirección guardada
    const pick = zone ? Promise.resolve(zone) : user ? addressApi.list().then((list) => list[0] || null).catch(() => null) : Promise.resolve(null);
    pick
      .then((z) => catalogApi.home(z?.city ? { state: z.state, city: z.city } : undefined).then((d) => ({ d, z })))
      .then(({ d, z }) => {
        setData({ ...d, zone: z?.city ? { state: z.state, city: z.city } : null });
      })
      .catch(() => setError(true));
  }, [user?.id, zone]); // eslint-disable-line react-hooks/exhaustive-deps

  const chooseZone = (value) => {
    const next = value ? JSON.parse(value) : null;
    try {
      if (next) localStorage.setItem("yp_zone", value);
      else localStorage.removeItem("yp_zone");
    } catch {
      /* sin almacenamiento */
    }
    setZone(next);
  };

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

  return (
    <>
      <h1 className="sr-only">YonkeParts: autopartes nuevas y usadas cerca de ti</h1>
      <AdCarousel banners={data.banners} />
      <QuickBar zone={data.zone} cities={data.cities || []} onZone={chooseZone} />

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


      <SponsoredRow ads={data.sponsored || []} priceFrom={data.ad_prices?.cuadro} />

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

      {data.bundles?.length > 0 && (
        <section className="container section">
          <div className="section-head">
            <h2>Paquetes</h2>
            <span className="muted small">Varias piezas juntas, a mejor precio</span>
          </div>
          <BundleGrid bundles={data.bundles} />
        </section>
      )}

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
