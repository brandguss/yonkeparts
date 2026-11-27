import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { socialApi } from "../api/services";
import { EmptyState, Loader, VerifiedBadge } from "../components/common";
import ProfileHeader from "../components/ProfileHeader";
import ReportModal from "../components/ReportModal";
import { FavoriteButton, WhatsAppButton } from "../components/social";
import { useAuth } from "../context/AuthContext";
import { ProfileCatalog, ProfileReviews } from "./StorePage";

/** Perfil público de un vendedor (particular o dueño de tiendas). */
export default function SellerPage() {
  const { username } = useParams();
  const { user } = useAuth();
  const [seller, setSeller] = useState(null);
  const [tab, setTab] = useState("catalogo");
  const [error, setError] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);

  useEffect(() => {
    setSeller(null);
    socialApi.seller(username).then(setSeller).catch(() => setError(true));
  }, [username]);

  if (error) return <div className="container"><EmptyState icon="fa-user-slash" title="Este vendedor no está disponible" /></div>;
  if (!seller) return <Loader />;
  const isMe = user?.username === seller.username;

  return (
    <div className="profile-page">
      <ProfileHeader
        avatar={seller.avatar}
        avatarIcon="fa-user"
        name={seller.first_name || seller.username}
        verified={seller.is_verified}
        planBadge={seller.plan_badge}
        subtitle={`@${seller.username}`}
        rating={seller.rating}
        since={seller.date_joined}
        stats={[
          [seller.parts_count, "piezas"],
          [seller.sales_completed, "ventas entregadas"],
          [seller.favorites_count, "seguidores"],
        ]}
        actions={
          isMe ? (
            <Link to="/panel/perfil" className="btn btn-dark">
              <i className="fa-solid fa-pen" aria-hidden="true" /> Editar perfil
            </Link>
          ) : (
            <>
              <WhatsAppButton href={seller.whatsapp_link} label="Escribir por WhatsApp" />
              <FavoriteButton seller={seller.username} initial={seller.is_favorite} />
            </>
          )
        }
      />
      <div className="container">
        {seller.stores.length > 0 && (
          <div className="seller-stores">
            <span className="muted">Tiendas:</span>
            {seller.stores.map((s) => (
              <Link key={s.id} to={`/tiendas/${s.slug}`} className="store-pill">
                {s.logo ? <img src={s.logo} alt="" /> : <i className="fa-solid fa-store" aria-hidden="true" />}
                <span>{s.name}</span>
                {(s.is_verified || s.is_official) && <VerifiedBadge official={s.is_official} />}
              </Link>
            ))}
          </div>
        )}
        <nav className="tabs profile-tabs" role="tablist">
          {[
            ["catalogo", "Piezas", "fa-boxes-stacked"],
            ["resenas", `Calificaciones (${seller.rating.count})`, "fa-star"],
          ].map(([key, label, icon]) => (
            <button key={key} role="tab" aria-selected={tab === key} className={tab === key ? "active" : ""} onClick={() => setTab(key)}>
              <i className={`fa-solid ${icon}`} aria-hidden="true" /> {label}
            </button>
          ))}
        </nav>
        <div className="tab-panel" key={tab}>
          {tab === "catalogo" && <ProfileCatalog filter={{ seller: seller.username }} />}
          {tab === "resenas" && <ProfileReviews params={{ seller: seller.username }} rating={seller.rating} />}
        </div>
        {user && !isMe && (
          <button className="link-btn danger report-link" onClick={() => setReportOpen(true)}>
            <i className="fa-regular fa-flag" aria-hidden="true" /> Reportar vendedor
          </button>
        )}
      </div>
      <ReportModal open={reportOpen} onClose={() => setReportOpen(false)} target={{ type: "user", id: seller.id, label: "vendedor" }} />
    </div>
  );
}
