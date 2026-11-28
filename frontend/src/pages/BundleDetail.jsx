/** Página pública de un paquete: piezas incluidas, ahorro, contacto directo y Pago protegido. */
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { bundleApi, leadApi } from "../api/services";
import ContactButtons from "../components/ContactButtons";
import { EmptyState, Loader } from "../components/common";
import { useCart } from "../context/CartContext";
import { formatMoney } from "../utils/format";
import { protectedFee } from "../utils/fees";

export default function BundleDetail() {
  const { id } = useParams();
  const { addBundle, busy } = useCart();
  const [bundle, setBundle] = useState(null);
  const [error, setError] = useState(false);
  const [quantity, setQuantity] = useState(1);

  useEffect(() => {
    setBundle(null);
    bundleApi
      .get(id)
      .then((b) => {
        setBundle(b);
        if (!b.is_owner) leadApi.track("vista", { bundle: b.id });
      })
      .catch(() => setError(true));
  }, [id]);

  if (error) return <div className="container"><EmptyState icon="fa-boxes-packing" title="Este paquete ya no está disponible" action={<Link to="/buscar" className="btn btn-dark">Buscar piezas</Link>} /></div>;
  if (!bundle) return <Loader />;

  const available = bundle.available_quantity > 0 && bundle.status === "activo";
  const fee = protectedFee(Number(bundle.price) * quantity);

  return (
    <div className="container page bundle-detail">
      <nav className="breadcrumb" aria-label="Ruta">
        {bundle.store ? <Link to={`/tiendas/${bundle.store.slug}`}>{bundle.store.name}</Link> : <span>{bundle.seller_username}</span>}
        <i className="fa-solid fa-chevron-right" aria-hidden="true" />
        <span>Paquetes</span>
      </nav>
      <div className="bundle-layout">
        <div className="stack">
          <p className="bundle-kicker">
            <i className="fa-solid fa-boxes-packing" aria-hidden="true" /> Paquete de {bundle.items.length} piezas
          </p>
          <h1>{bundle.title}</h1>
          {bundle.description && <p className="muted">{bundle.description}</p>}
          <ul className="bundle-items">
            {bundle.items.map((item) => (
              <li key={item.part}>
                <Link to={`/partes/${item.part}`} className="bundle-item">
                  <span className="order-thumb">{item.image ? <img src={item.image} alt="" /> : <i className="fa-solid fa-box" aria-hidden="true" />}</span>
                  <span className="bundle-item-text">
                    <strong>
                      {item.quantity > 1 && `${item.quantity} × `}
                      {item.title}
                    </strong>
                    <small className="muted">{item.fitment}</small>
                  </span>
                  <span className="bundle-item-price">{formatMoney(Number(item.price) * item.quantity)}</span>
                </Link>
              </li>
            ))}
          </ul>
        </div>

        <aside className="card bundle-buy stack">
          <div className="price-block">
            <strong className="big-price">{formatMoney(bundle.price)}</strong>
            {Number(bundle.savings) > 0 && (
              <>
                <s>{formatMoney(bundle.regular_price)}</s>
                <span className="badge badge-orange">Ahorras {formatMoney(bundle.savings)}</span>
              </>
            )}
          </div>
          {bundle.is_owner ? (
            <Link to="/panel/paquetes" className="btn btn-dark">
              <i className="fa-solid fa-pen" aria-hidden="true" /> Editar paquete
            </Link>
          ) : available ? (
            <>
              <ContactButtons target={{ bundle: bundle.id }} whatsapp={bundle.whatsapp_link} phone={bundle.contact_phone} whatsappLabel="Preguntar por WhatsApp" />
              {bundle.online_payment ? (
                <div className="buy-box protected">
                  <p className="protected-title">
                    <i className="fa-solid fa-shield-halved" aria-hidden="true" /> <strong>Pago protegido disponible</strong>
                  </p>
                  {bundle.available_quantity > 1 && (
                    <label className="qty">
                      Cantidad
                      <select value={quantity} onChange={(e) => setQuantity(Number(e.target.value))}>
                        {Array.from({ length: Math.min(bundle.available_quantity, 10) }, (_, i) => i + 1).map((n) => (
                          <option key={n}>{n}</option>
                        ))}
                      </select>
                    </label>
                  )}
                  <p className="fee-breakdown">
                    Pagarías <strong>{formatMoney(Number(bundle.price) * quantity + fee)}</strong>: {formatMoney(Number(bundle.price) * quantity)} del paquete +{" "}
                    {formatMoney(fee)} de tarifa de Pago protegido.
                  </p>
                  <button className="btn btn-accent btn-lg" disabled={busy} onClick={() => addBundle(bundle.id, quantity)}>
                    <i className="fa-solid fa-cart-plus" aria-hidden="true" /> Agregar al carrito
                  </button>
                </div>
              ) : (
                <p className="muted small">Este vendedor atiende por contacto directo: acuerden pago y entrega por WhatsApp o teléfono.</p>
              )}
            </>
          ) : (
            <p className="muted">Este paquete no está disponible por ahora: falta existencia de alguna pieza.</p>
          )}
          <small className="muted">
            <i className="fa-solid fa-location-dot" aria-hidden="true" /> {bundle.location_city || "Ubicación no indicada"} · Las piezas se recogen juntas.
          </small>
        </aside>
      </div>
    </div>
  );
}
