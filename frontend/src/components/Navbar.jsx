import { useEffect, useRef, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useCart } from "../context/CartContext";
import NotificationBell from "./NotificationBell";

export function Logo() {
  return (
    <Link to="/" className="logo" aria-label="YonkeParts, inicio">
      <span className="logo-mark" aria-hidden="true">
        <i className="fa-solid fa-gear" />
      </span>
      <span className="logo-text">
        Yonke<b>Parts</b>
      </span>
    </Link>
  );
}

export default function Navbar() {
  const { user, logout } = useAuth();
  const { cart } = useCart();
  const navigate = useNavigate();
  const location = useLocation();
  const [query, setQuery] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => setMenuOpen(false), [location.pathname]);

  useEffect(() => {
    const close = (e) => menuRef.current && !menuRef.current.contains(e.target) && setMenuOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  const search = (e) => {
    e.preventDefault();
    navigate(`/buscar${query.trim() ? `?q=${encodeURIComponent(query.trim())}` : ""}`);
  };

  return (
    <header className="navbar">
      <div className="container navbar-inner">
        <Logo />
        <form className="nav-search" onSubmit={search} role="search">
          <i className="fa-solid fa-magnifying-glass" aria-hidden="true" />
          <input
            type="search"
            placeholder="Alternador Tsuru, faro Jetta, número de parte…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Buscar autopartes"
          />
        </form>
        <nav className="nav-actions">
          <NavLink to="/tiendas" className="nav-link">
            <i className="fa-solid fa-map-location-dot" aria-hidden="true" /> Tiendas
          </NavLink>
          <NavLink to="/autos" className="nav-link">
            <i className="fa-solid fa-car-side" aria-hidden="true" /> Autos
          </NavLink>
          <NavLink to="/panel/publicar" className="btn btn-accent btn-sm nav-publish">
            <i className="fa-solid fa-plus" aria-hidden="true" /> Publicar pieza
          </NavLink>
          <Link to="/carrito" className="icon-btn cart-btn" aria-label={`Carrito, ${cart.count} piezas`}>
            <i className="fa-solid fa-cart-shopping" aria-hidden="true" />
            {cart.count > 0 && (
              <span className="cart-count" key={cart.count}>
                {cart.count}
              </span>
            )}
          </Link>
          {user && <NotificationBell />}
          {user ? (
            <div className="user-menu" ref={menuRef}>
              <button className="user-btn" onClick={() => setMenuOpen((o) => !o)} aria-expanded={menuOpen}>
                {user.avatar ? (
                  <img src={user.avatar} alt="" />
                ) : (
                  <span className="avatar-initial">{user.username[0].toUpperCase()}</span>
                )}
                <span className="user-name">{user.username}</span>
                <i className="fa-solid fa-chevron-down" aria-hidden="true" />
              </button>
              {menuOpen && (
                <div className="dropdown">
                  <Link to="/panel">
                    <i className="fa-solid fa-gauge" aria-hidden="true" /> Mi panel
                  </Link>
                  <Link to="/mis-compras">
                    <i className="fa-solid fa-bag-shopping" aria-hidden="true" /> Mis compras
                  </Link>
                  <Link to="/panel/ventas">
                    <i className="fa-solid fa-cash-register" aria-hidden="true" /> Mis ventas
                  </Link>
                  <Link to="/panel/tiendas">
                    <i className="fa-solid fa-store" aria-hidden="true" /> Mis tiendas
                  </Link>
                  <Link to="/panel/equipo">
                    <i className="fa-solid fa-people-group" aria-hidden="true" /> Mi equipo
                  </Link>
                  <Link to="/panel/trabajo">
                    <i className="fa-solid fa-id-badge" aria-hidden="true" /> Donde trabajo
                  </Link>
                  <Link to="/panel/garage">
                    <i className="fa-solid fa-warehouse" aria-hidden="true" /> Mi garage
                  </Link>
                  <Link to="/panel/alertas">
                    <i className="fa-solid fa-bell" aria-hidden="true" /> Mis alertas
                  </Link>
                  <Link to="/panel/autos">
                    <i className="fa-solid fa-car-side" aria-hidden="true" /> Mis autos en venta
                  </Link>
                  <Link to="/panel/favoritos">
                    <i className="fa-solid fa-heart" aria-hidden="true" /> Favoritos
                  </Link>
                  <Link to="/panel/plan">
                    <i className="fa-solid fa-bolt" aria-hidden="true" /> Mi plan {user.plan?.has_badge && <span className="plan-badge">{user.plan.name}</span>}
                  </Link>
                  {user.is_moderator && (
                    <Link to="/admin">
                      <i className="fa-solid fa-user-shield" aria-hidden="true" /> Administración
                    </Link>
                  )}
                  <button
                    onClick={async () => {
                      await logout();
                      navigate("/");
                    }}
                  >
                    <i className="fa-solid fa-right-from-bracket" aria-hidden="true" /> Cerrar sesión
                  </button>
                </div>
              )}
            </div>
          ) : (
            <Link to="/login" className="btn btn-light btn-sm">
              Iniciar sesión
            </Link>
          )}
        </nav>
      </div>
    </header>
  );
}

export function Footer() {
  return (
    <footer className="footer">
      <div className="container footer-inner">
        <div>
          <Logo />
          <p>Autopartes nuevas y usadas, directo de yonkes y tiendas de tu ciudad.</p>
        </div>
        <div className="footer-links">
          <Link to="/buscar">Buscar piezas</Link>
          <Link to="/buscar?on_offer=true">Ofertas</Link>
          <Link to="/panel/publicar">Vender una pieza</Link>
          <Link to="/panel/tiendas">Abrir mi tienda</Link>
          <Link to="/tiendas">Directorio de tiendas</Link>
          <Link to="/autos">Autos en venta</Link>
          <Link to="/vender">Planes para vendedores</Link>
        </div>
        <div className="footer-links">
          <Link to="/terminos">Términos y Condiciones</Link>
          <Link to="/privacidad">Aviso de Privacidad</Link>
          <Link to="/privacidad/derechos-arco">Derechos ARCO</Link>
          <Link to="/cookies">Cookies y almacenamiento</Link>
          <Link to="/insignias">¿Qué significan las insignias?</Link>
        </div>
        <small>
          © {new Date().getFullYear()} YonkeParts
          <br />
          <a href="https://www.gob.mx/profeco" target="_blank" rel="noreferrer">
            Profeco
          </a>
        </small>
      </div>
    </footer>
  );
}
