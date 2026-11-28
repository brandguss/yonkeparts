import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { catalogApi } from "../api/services";
import { EmptyState, Pagination, SkeletonGrid } from "../components/common";
import MapView from "../components/MapView";
import { CreateAlertButton, VehiclePicker } from "../components/garage";
import { PartGrid } from "../components/PartCard";
import { fitment, formatMoney } from "../utils/format";
import useMeta from "../utils/useMeta";

const FILTER_KEYS = ["q", "category", "make", "model", "year", "condition", "state", "city", "price_min", "price_max", "on_offer", "ordering"];

/** Catálogo con filtros sincronizados con la URL (se pueden compartir búsquedas). */
export default function Search() {
  const meta = useMeta();
  const [params, setParams] = useSearchParams();
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(true);
  const [showFilters, setShowFilters] = useState(false);
  const page = Number(params.get("page") || 1);
  const mapMode = params.get("vista") === "mapa";

  // Borrador local de filtros (se aplica al presionar "Aplicar")
  const [draft, setDraft] = useState({});
  useEffect(() => {
    setDraft(Object.fromEntries(FILTER_KEYS.map((k) => [k, params.get(k) || ""])));
  }, [params]);

  useEffect(() => {
    setLoading(true);
    const query = Object.fromEntries([...params.entries()].filter(([k, v]) => v && k !== "vista"));
    // En vista de mapa traemos hasta 60 piezas que tengan ubicación
    if (params.get("vista") === "mapa") Object.assign(query, { has_location: true, page_size: 60, page: 1 });
    catalogApi
      .parts(query)
      .then(setResult)
      .finally(() => setLoading(false));
  }, [params]);

  const apply = (values) => {
    const clean = Object.fromEntries(Object.entries(values).filter(([, v]) => v));
    setParams(clean);
    setShowFilters(false);
  };

  const set = (key) => (e) => {
    const value = e.target.type === "checkbox" ? (e.target.checked ? "true" : "") : e.target.value;
    setDraft({ ...draft, [key]: value });
  };

  const activeCount = FILTER_KEYS.filter((k) => k !== "ordering" && k !== "q" && params.get(k)).length;

  return (
    <div className="container search-page">
      <div className="search-head">
        <h1>{params.get("q") ? `Resultados para “${params.get("q")}”` : "Catálogo de autopartes"}</h1>
        <div className="search-tools">
          <div className="view-toggle" role="group" aria-label="Vista">
            <button className={!mapMode ? "active" : ""} onClick={() => apply({ ...Object.fromEntries(params), vista: "" })}>
              <i className="fa-solid fa-grip" aria-hidden="true" /> Lista
            </button>
            <button className={mapMode ? "active" : ""} onClick={() => apply({ ...Object.fromEntries(params), vista: "mapa", page: "" })}>
              <i className="fa-solid fa-map-location-dot" aria-hidden="true" /> Mapa
            </button>
          </div>
          <button className="btn btn-ghost filters-toggle" onClick={() => setShowFilters((s) => !s)}>
            <i className="fa-solid fa-sliders" aria-hidden="true" /> Filtros {activeCount > 0 && `(${activeCount})`}
          </button>
          <select
            value={params.get("ordering") || "-created_at"}
            onChange={(e) => apply({ ...Object.fromEntries(params), ordering: e.target.value, page: "" })}
            aria-label="Ordenar"
          >
            {meta?.ordering.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="search-extras">
        <VehiclePicker
          activeParams={Object.fromEntries(params)}
          onPick={(p) => {
            const base = Object.fromEntries([...params.entries()].filter(([k]) => !["make", "model", "year", "page"].includes(k)));
            apply(p ? { ...base, ...p } : base);
          }}
        />
        <CreateAlertButton
          params={Object.fromEntries(params)}
          suggestedName={[params.get("q"), params.get("make"), params.get("model"), params.get("year")].filter(Boolean).join(" ")}
        />
      </div>

      <div className="search-layout">
        <aside className={`filters ${showFilters ? "open" : ""}`}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              apply({ ...draft, vista: params.get("vista") || "", page: "" });
            }}
            className="stack"
          >
            <label>
              Buscar
              <input value={draft.q || ""} onChange={set("q")} placeholder="Pieza o número de parte" />
            </label>
            <label>
              Categoría
              <select value={draft.category || ""} onChange={set("category")}>
                <option value="">Todas</option>
                {meta?.categories.map((c) => (
                  <option key={c.id} value={c.slug}>
                    {c.name}
                  </option>
                ))}
              </select>
            </label>
            <fieldset>
              <legend>Tu vehículo</legend>
              <select value={draft.make || ""} onChange={set("make")} aria-label="Marca">
                <option value="">Marca</option>
                {meta?.makes.map((m) => (
                  <option key={m.id} value={m.slug}>
                    {m.name}
                  </option>
                ))}
              </select>
              <input value={draft.model || ""} onChange={set("model")} placeholder="Modelo" aria-label="Modelo" />
              <select value={draft.year || ""} onChange={set("year")} aria-label="Año">
                <option value="">Año</option>
                {meta?.years.map((y) => (
                  <option key={y} value={y}>
                    {y}
                  </option>
                ))}
              </select>
            </fieldset>
            <label>
              Condición
              <select value={draft.condition || ""} onChange={set("condition")}>
                <option value="">Cualquiera</option>
                {meta?.conditions.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </select>
            </label>
            <fieldset>
              <legend>Ubicación</legend>
              <select value={draft.state || ""} onChange={set("state")} aria-label="Estado">
                <option value="">Todo México</option>
                {meta?.states.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
              <input value={draft.city || ""} onChange={set("city")} placeholder="Ciudad" aria-label="Ciudad" />
            </fieldset>
            <fieldset>
              <legend>Precio (MXN)</legend>
              <div className="row">
                <input type="number" min="0" value={draft.price_min || ""} onChange={set("price_min")} placeholder="Mín." aria-label="Precio mínimo" />
                <input type="number" min="0" value={draft.price_max || ""} onChange={set("price_max")} placeholder="Máx." aria-label="Precio máximo" />
              </div>
            </fieldset>
            <label className="check">
              <input type="checkbox" checked={draft.on_offer === "true"} onChange={set("on_offer")} /> Solo piezas en oferta
            </label>
            <button className="btn btn-dark">Aplicar filtros</button>
            {activeCount > 0 && (
              <button type="button" className="btn btn-ghost" onClick={() => apply({ q: params.get("q") || "" })}>
                Limpiar filtros
              </button>
            )}
          </form>
        </aside>

        <section className="search-results">
          {loading ? (
            <SkeletonGrid count={9} />
          ) : mapMode ? (
            <div className="search-map">
              <p className="muted">
                {result.count} pieza{result.count !== 1 && "s"} con ubicación. Las de tiendas se ven con pin; las de vendedores particulares, como un área aproximada.
              </p>
              <MapView
                height={520}
                points={result.results.map((p) => ({
                  id: p.id,
                  ...p.map_point,
                  kind: p.store ? (p.store.is_official ? "official" : "store") : "part",
                  title: p.title,
                  subtitle: `${formatMoney(p.final_price)} · ${fitment(p)}`,
                  image: p.main_image,
                  link: `/partes/${p.id}`,
                }))}
              />
              <PartGrid parts={result.results.slice(0, 12)} />
            </div>
          ) : result?.results.length ? (
            <>
              <p className="muted">{result.count} pieza{result.count !== 1 && "s"} encontrada{result.count !== 1 && "s"}</p>
              <PartGrid parts={result.results} />
              <Pagination page={page} count={result.count} onChange={(p) => apply({ ...Object.fromEntries(params), page: String(p) })} />
            </>
          ) : (
            <EmptyState
              icon="fa-magnifying-glass"
              title="No encontramos piezas con esos filtros"
              action={
                <Link to={`/panel/busco?nueva&q=${encodeURIComponent(params.get("q") || "")}`} className="btn btn-accent">
                  <i className="fa-solid fa-hand" aria-hidden="true" /> Pídela a los yonkes
                </Link>
              }
            >
              Prueba quitando el año o buscando solo por marca. O pídela: los yonkes de tu zona te dicen si la tienen y a qué precio.
            </EmptyState>          )}
        </section>
      </div>
    </div>
  );
}
