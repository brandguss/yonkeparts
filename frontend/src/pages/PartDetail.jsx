import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { errorMessage } from "../api/client";
import { catalogApi, leadApi, reviewApi } from "../api/services";
import ContactButtons from "../components/ContactButtons";
import { SoldOutsideModal, asSoldProduct } from "../components/inventory";
import { EmptyState, Field, Loader, StarRating, StatusBadge, VerifiedBadge } from "../components/common";
import MapView from "../components/MapView";
import ReportModal from "../components/ReportModal";
import { FavoriteButton, PlanBadge } from "../components/social";
import { useAuth } from "../context/AuthContext";
import { useCart } from "../context/CartContext";
import { useToast } from "../context/ToastContext";
import { fitment, formatDate, formatMoney, timeAgo } from "../utils/format";

/** Misma regla que el servidor: 5% del total con mínimo de $19. */
const protectedFee = (amount) => (amount > 0 ? Math.max(Math.round(amount * 5) / 100, 19) : 0);

function Reviews({ part }) {
  const { user } = useAuth();
  const toast = useToast();
  const [reviews, setReviews] = useState([]);
  const [form, setForm] = useState({ rating: 0, comment: "" });
  const [saving, setSaving] = useState(false);
  const [reporting, setReporting] = useState(null);

  const load = () => reviewApi.list(part.id).then((d) => setReviews(d.results || d));
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [part.id]);

  const mine = reviews.find((r) => r.is_mine);

  const submit = async (e) => {
    e.preventDefault();
    if (!form.rating) return toast.error("Elige de 1 a 5 estrellas.");
    setSaving(true);
    try {
      if (mine) await reviewApi.update(mine.id, form);
      else await reviewApi.create({ ...form, part: part.id });
      toast.success("Calificación guardada.");
      setForm({ rating: 0, comment: "" });
      load();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="reviews">
      <h2>
        Calificaciones {part.rating_count > 0 && <StarRating value={part.rating_avg} count={part.rating_count} />}
      </h2>
      {user && !part.is_owner && (
        <form className="review-form" onSubmit={submit}>
          <p>{mine ? "Actualiza tu calificación" : "¿Ya conoces esta pieza o al vendedor?"}</p>
          <StarRating value={form.rating} onChange={(rating) => setForm({ ...form, rating })} size="lg" />
          <Field htmlFor="comment">
            <textarea
              id="comment"
              rows={3}
              maxLength={1000}
              placeholder="Cuenta cómo te fue (opcional)"
              value={form.comment}
              onChange={(e) => setForm({ ...form, comment: e.target.value })}
            />
          </Field>
          <button className="btn btn-dark" disabled={saving}>
            {saving ? "Guardando…" : "Publicar calificación"}
          </button>
        </form>
      )}
      {reviews.length === 0 ? (
        <p className="muted">Todavía nadie califica esta pieza.</p>
      ) : (
        <ul className="review-list">
          {reviews.map((r) => (
            <li key={r.id}>
              <div className="review-head">
                <strong>{r.author_username}</strong>
                <StarRating value={r.rating} size="sm" />
                {r.verified_purchase && (
                  <span className="badge badge-green">
                    <i className="fa-solid fa-bag-shopping" aria-hidden="true" /> Compra verificada
                  </span>
                )}
                {r.direct_deal && (
                  <span className="badge badge-teal" title="El vendedor registró la venta y el comprador la confirmó. El pago fue por fuera de la app.">
                    <i className="fa-solid fa-handshake" aria-hidden="true" /> Trato directo confirmado
                  </span>
                )}
                <small className="muted">{timeAgo(r.created_at)}</small>
                {user && !r.is_mine && (
                  <button className="link-btn" onClick={() => setReporting(r)}>
                    Reportar
                  </button>
                )}
              </div>
              {r.comment && <p>{r.comment}</p>}
            </li>
          ))}
        </ul>
      )}
      <ReportModal
        open={!!reporting}
        onClose={() => setReporting(null)}
        target={reporting && { type: "review", id: reporting.id, label: "calificación" }}
      />
    </section>
  );
}

export default function PartDetail() {
  const [selling, setSelling] = useState(null); // «Vendí por fuera» (solo el dueño)
  const { id } = useParams();
  const { user } = useAuth();
  const { add, busy } = useCart();
  const [part, setPart] = useState(null);
  const [error, setError] = useState(false);
  const [photo, setPhoto] = useState(0);
  const [quantity, setQuantity] = useState(1);
  const [reportOpen, setReportOpen] = useState(false);

  useEffect(() => {
    setPart(null);
    setPhoto(0);
    catalogApi
      .part(id)
      .then((p) => {
        setPart(p);
        if (!p.is_owner) leadApi.track("vista", { part: p.id }); // cuenta como vista para las estadísticas
      })
      .catch(() => setError(true));
  }, [id]);

  if (error)
    return (
      <div className="container">
        <EmptyState icon="fa-circle-question" title="Esta pieza ya no está disponible" action={<Link to="/buscar" className="btn btn-dark">Buscar otras piezas</Link>} />
      </div>
    );
  if (!part) return <Loader />;

  const hasOffer = part.offer && Number(part.final_price) < Number(part.price);
  const images = part.images.length ? part.images : [null];
  const specs = [
    ["Categoría", part.category?.name],
    ["Marca", part.make?.name || "Universal"],
    ["Modelo", part.vehicle_model],
    ["Años", part.year_from || part.year_to ? `${part.year_from || "…"} – ${part.year_to || "…"}` : null],
    ["Motor", part.engine],
    ["Número de parte", part.part_number],
    ["Posición", part.position ? part.position_label : null],
    ["Condición", <span className={`cond-text-${part.condition}`}>{part.condition_label}</span>],
    ["Disponibles", part.stock],
  ].filter(([, v]) => v !== null && v !== undefined && v !== "");

  return (
    <div className="container part-detail">
      <nav className="breadcrumb" aria-label="Ruta">
        <Link to="/buscar">Catálogo</Link>
        <i className="fa-solid fa-chevron-right" aria-hidden="true" />
        <Link to={`/buscar?category=${part.category.slug}`}>{part.category.name}</Link>
      </nav>

      <div className="part-detail-grid">
        <div className="gallery">
          <div className="gallery-main">
            {images[photo] ? (
              <img src={images[photo].image} alt={part.title} />
            ) : (
              <div className="photo-placeholder big" aria-hidden="true">
                <i className="fa-solid fa-car-battery" />
              </div>
            )}
            {hasOffer && <span className="offer-ribbon big">-{part.offer.discount_percent}%</span>}
          </div>
          {part.images.length > 1 && (
            <div className="gallery-thumbs">
              {part.images.map((img, i) => (
                <button key={img.id} className={i === photo ? "active" : ""} onClick={() => setPhoto(i)} aria-label={`Foto ${i + 1}`}>
                  <img src={img.image} alt="" />
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="part-info">
          <p className="part-fitment big">{fitment(part)}</p>
          <h1>{part.title}</h1>
          <div className="part-info-meta">
            <StatusBadge status={part.status} label={part.status_label} />
            <span className="muted">Publicada {timeAgo(part.created_at)}</span>
            <span className="muted">
              <i className="fa-regular fa-eye" aria-hidden="true" /> {part.views_count}
            </span>
          </div>

          <div className="price-block">
            <strong>{formatMoney(part.final_price)}</strong>
            {hasOffer && (
              <>
                <s>{formatMoney(part.price)}</s>
                <span className="badge badge-orange">
                  {part.offer.title || "Oferta"}
                  {part.offer.ends_at && ` hasta el ${formatDate(part.offer.ends_at)}`}
                </span>
              </>
            )}
          </div>

          {part.is_owner ? (
            <div className="owner-box">
              <p>Esta pieza es tuya. {part.stock > 0 && `Tienes ${part.stock} en existencia.`}</p>
              <div className="row wrap">
                <Link to={`/panel/piezas/${part.id}/editar`} className="btn btn-dark">
                  <i className="fa-solid fa-pen" aria-hidden="true" /> Editar pieza
                </Link>
                {part.stock > 0 && ["activa", "pausada"].includes(part.status) && (
                  <button className="btn btn-ghost" onClick={() => setSelling(asSoldProduct(part))}>
                    <i className="fa-solid fa-handshake" aria-hidden="true" /> Vendí por fuera
                  </button>
                )}
              </div>
              {selling && (
                <SoldOutsideModal
                  product={selling}
                  onClose={() => setSelling(null)}
                  onDone={() => catalogApi.part(part.id).then(setPart)}
                />
              )}
            </div>
          ) : part.status === "activa" && part.stock > 0 ? (
            <div className="stack">
            {/* Contacto directo: la forma principal de comprar */}
            <ContactButtons
              target={{ part: part.id }}
              whatsapp={part.whatsapp_link}
              phone={part.contact_phone}
              directions={part.directions_url}
              whatsappLabel="Preguntar por WhatsApp"
            />
            {part.online_payment ? (
            <div className="buy-box protected">
              <p className="protected-title">
                <i className="fa-solid fa-shield-halved" aria-hidden="true" /> <strong>Pago protegido disponible</strong>
              </p>
              <small className="muted">
                Pagas en línea y recoges con código QR. Si no te entregan la pieza, te devolvemos todo.
              </small>
              <p className="fee-breakdown">
                Pagarías <strong>{formatMoney(Number(part.final_price) * quantity + protectedFee(Number(part.final_price) * quantity))}</strong>:{" "}
                {formatMoney(Number(part.final_price) * quantity)} de la pieza + {formatMoney(protectedFee(Number(part.final_price) * quantity))} de
                tarifa de Pago protegido (5%, mínimo $19). Por contacto directo no hay tarifa.
              </p>
              {part.stock > 1 && (
                <label className="qty">
                  Cantidad
                  <select value={quantity} onChange={(e) => setQuantity(Number(e.target.value))}>
                    {Array.from({ length: Math.min(part.stock, 10) }, (_, i) => i + 1).map((n) => (
                      <option key={n}>{n}</option>
                    ))}
                  </select>
                </label>
              )}
              <button className="btn btn-accent btn-lg" disabled={busy} onClick={() => add(part.id, quantity)}>
                <i className="fa-solid fa-cart-plus" aria-hidden="true" /> Agregar al carrito
              </button>
            </div>
            ) : (
              <p className="muted small">
                <i className="fa-solid fa-handshake" aria-hidden="true" /> Este vendedor atiende por contacto directo: acuerden precio y entrega
                por WhatsApp o teléfono. Revisa la pieza antes de pagar.
              </p>
            )}
            </div>
          ) : (
            <p className="muted">Esta pieza no está disponible por ahora.</p>
          )}

          {part.bundles?.length > 0 && (
            <div className="bundle-hint">
              <i className="fa-solid fa-boxes-packing" aria-hidden="true" />
              <div>
                <strong>También viene en paquete</strong>
                {part.bundles.map((b) => (
                  <Link key={b.id} to={`/paquetes/${b.id}`} className="link">
                    {b.title} · {formatMoney(b.price)}
                  </Link>
                ))}
              </div>
            </div>
          )}

          {part.fits_my_vehicles !== null && part.fits_my_vehicles !== undefined && !part.is_owner && (
            <div className={`fit-box ${part.fits_my_vehicles.length ? "ok" : "no"}`}>
              <i className={`fa-solid ${part.fits_my_vehicles.length ? "fa-circle-check" : "fa-circle-question"}`} aria-hidden="true" />
              <div>
                {part.fits_my_vehicles.length ? (
                  <strong>Parece compatible con tu {part.fits_my_vehicles.map((v) => v.label).join(", ")}</strong>
                ) : (
                  <strong>No coincide con los autos de tu garage</strong>
                )}
                <small>Compatibilidad orientativa según marca, modelo y años. Confirma el número de parte con el vendedor.</small>
              </div>
            </div>
          )}

          <div className="pickup-note">
            <i className="fa-solid fa-location-dot" aria-hidden="true" />
            <div>
              <strong>
                {part.location ? `${part.location.neighborhood ? part.location.neighborhood + ", " : ""}${part.location.city}, ${part.location.state}` : "Ubicación no indicada"}
              </strong>
              <small>
                {part.directions_url
                  ? "Ubicación de la tienda. Pregunta por disponibilidad antes de ir."
                  : "El vendedor te comparte la dirección exacta al contactarlo o en tu ticket de Pago protegido."}
              </small>
            </div>
          </div>

          <div className="seller-card">
            {part.store ? (
              <Link to={`/tiendas/${part.store.slug}`} className="seller-name">
                <i className="fa-solid fa-store" aria-hidden="true" /> {part.store.name}
              </Link>
            ) : (
              <Link to={`/vendedores/${part.seller.username}`} className="seller-name">
                <i className="fa-solid fa-user" aria-hidden="true" /> {part.seller.first_name || part.seller.username}
              </Link>
            )}
            {(part.store?.is_verified || part.store?.is_official || part.seller.is_verified) && (
              <VerifiedBadge official={part.store?.is_official} />
            )}
            <PlanBadge name={part.seller_badge} />
            {part.seller_rating.count > 0 && <StarRating value={part.seller_rating.avg} count={part.seller_rating.count} size="sm" />}
            <small className="muted">
              Vende en YonkeParts desde {formatDate(part.seller.date_joined)}
              {part.store && (
                <>
                  {" · "}
                  <Link to={`/vendedores/${part.seller.username}`}>Ver perfil del vendedor</Link>
                </>
              )}
            </small>
            {!part.is_owner && (
              <div className="seller-actions-row">
                {part.store ? (
                  <FavoriteButton store={part.store.slug} initial={part.is_favorite_store} compact />
                ) : (
                  <FavoriteButton seller={part.seller.username} initial={part.is_favorite_seller} compact />
                )}
              </div>
            )}
          </div>

          {user && !part.is_owner && (
            <button className="link-btn danger" onClick={() => setReportOpen(true)}>
              <i className="fa-regular fa-flag" aria-hidden="true" /> Reportar esta publicación
            </button>
          )}
        </div>
      </div>

      <section className="part-specs">
        <h2>Detalles de la pieza</h2>
        <dl className="spec-list">
          {specs.map(([label, value]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
        {part.description && (
          <div className="description">
            <h3>Descripción del vendedor</h3>
            <p>{part.description}</p>
          </div>
        )}
      </section>

      <section className="part-location">
        <h2>Dónde está la pieza</h2>
        {part.map_point ? (
          <>
            <MapView
              height={340}
              points={[
                {
                  id: part.id,
                  ...part.map_point,
                  kind: part.store ? (part.store.is_official ? "official" : "store") : "part",
                  title: part.store ? part.store.name : part.title,
                  subtitle: part.location ? `${part.location.neighborhood ? part.location.neighborhood + ", " : ""}${part.location.city}` : "",
                },
              ]}
            />
            <small className="muted">
              {part.map_point.approx
                ? "Ubicación aproximada (1 km a la redonda). La dirección exacta aparece en tu ticket al pagar."
                : "Ubicación de la tienda. La dirección completa también aparece en tu ticket al pagar."}
            </small>
          </>
        ) : (
          <p className="muted">El vendedor no marcó la ubicación en el mapa.</p>
        )}
      </section>

      <Reviews part={part} />
      <ReportModal open={reportOpen} onClose={() => setReportOpen(false)} target={{ type: "part", id: part.id, label: "publicación" }} />
    </div>
  );
}
