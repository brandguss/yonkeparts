import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { lazy, Suspense, useEffect } from "react";
import Navbar, { Footer } from "./components/Navbar";
import { Loader, ProtectedRoute } from "./components/common";

import Home from "./pages/Home";

// El resto de las pantallas se descarga solo cuando se abre (el inicio carga mucho más rápido en celular)
const page = (loader, name = "default") => lazy(() => loader().then((m) => ({ default: m[name] })));

const Search = page(() => import("./pages/Search"));
const PartDetail = page(() => import("./pages/PartDetail"));
const Login = page(() => import("./pages/Auth"), "Login");
const Register = page(() => import("./pages/Auth"), "Register");
const Cart = page(() => import("./pages/Cart"));
const Checkout = page(() => import("./pages/Checkout"));
const CheckoutResult = page(() => import("./pages/CheckoutResult"));
const MyOrders = page(() => import("./pages/MyOrders"));
const OrderDetail = page(() => import("./pages/OrderDetail"));
const Ticket = page(() => import("./pages/Ticket"));
const StorePage = page(() => import("./pages/StorePage"));
const SellerPage = page(() => import("./pages/SellerPage"));
const StoresDirectory = page(() => import("./pages/StoresDirectory"));
const Pricing = page(() => import("./pages/Pricing"));
const Notifications = page(() => import("./pages/Notifications"));
const VehiclesPage = page(() => import("./pages/Vehicles"));
const VehicleDetail = page(() => import("./pages/Vehicles"), "VehicleDetail");
const NotFound = page(() => import("./pages/NotFound"));
const ArcoRequestPage = page(() => import("./pages/Legal"), "ArcoRequestPage");
const LegalDocumentPage = page(() => import("./pages/Legal"), "LegalDocumentPage");
import LegalGate, { StorageNotice } from "./components/LegalGate";
import DemoBanner from "./components/DemoBanner";
const PanelLayout = page(() => import("./pages/panel/PanelLayout"));
const PanelHome = page(() => import("./pages/panel/PanelHome"));
const MyParts = page(() => import("./pages/panel/MyParts"));
const PartWizard = page(() => import("./pages/panel/PartWizard"));
const MyStores = page(() => import("./pages/panel/MyStores"));
const Addresses = page(() => import("./pages/panel/Addresses"));
const DeliverOrder = page(() => import("./pages/panel/DeliverOrder"));
const Profile = page(() => import("./pages/panel/Profile"));
const Orders = page(() => import("./pages/panel/Orders"));
const Wanted = page(() => import("./pages/panel/Wanted"));
const WantedDetail = page(() => import("./pages/panel/Wanted"), "WantedDetail");
const WantedInbox = page(() => import("./pages/panel/WantedInbox"));
const Favorites = page(() => import("./pages/panel/Favorites"));
const MyPlan = page(() => import("./pages/panel/MyPlan"));
const Garage = page(() => import("./pages/panel/Garage"));
const Alerts = page(() => import("./pages/panel/Alerts"));
const MyVehicles = page(() => import("./pages/panel/MyVehicles"));
const VehicleListingForm = page(() => import("./pages/panel/MyVehicles"), "VehicleListingForm");
const Team = page(() => import("./pages/panel/Team"));
const MyWork = page(() => import("./pages/panel/MyWork"));
const Stats = page(() => import("./pages/panel/Stats"));
const ImportParts = page(() => import("./pages/panel/ImportParts"));
const MyBundles = page(() => import("./pages/panel/MyBundles"));
const DirectSales = page(() => import("./pages/panel/DirectSales"));
const Advertise = page(() => import("./pages/panel/Advertise"));
const MyAds = page(() => import("./pages/panel/MyAds"));
const AdminAds = page(() => import("./pages/admin/AdminAds"));
const BundleDetail = page(() => import("./pages/BundleDetail"));
const BadgesPage = page(() => import("./pages/Badges"));
const AdminLayout = page(() => import("./pages/admin/AdminLayout"));
const AdminOverview = page(() => import("./pages/admin/AdminOverview"));
const AdminUsers = page(() => import("./pages/admin/AdminUsers"));
const AdminStores = page(() => import("./pages/admin/AdminStores"));
const AdminReports = page(() => import("./pages/admin/AdminReports"));
const AdminReviews = page(() => import("./pages/admin/AdminReviews"));
const AdminBanners = page(() => import("./pages/admin/AdminBanners"));
const AdminRevenue = page(() => import("./pages/admin/AdminRevenue"));
const AdminArco = page(() => import("./pages/admin/AdminArco"));

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

export default function App() {
  const { pathname } = useLocation();
  const bare = pathname.startsWith("/ticket/"); // El ticket se imprime sin navbar

  return (
    <>
      <ScrollToTop />
      {!bare && <DemoBanner />}
      {!bare && <Navbar />}
      <main className={bare ? "" : "app-main"}>
        <div className="page-transition" key={pathname.split("/").slice(0, 3).join("/")}>
        <Suspense fallback={<Loader />}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/buscar" element={<Search />} />
          <Route path="/partes/:id" element={<PartDetail />} />
          <Route path="/tiendas" element={<StoresDirectory />} />
          <Route path="/tiendas/:slug" element={<StorePage />} />
          <Route path="/vendedores/:username" element={<SellerPage />} />
          <Route path="/vender" element={<Pricing />} />
          <Route path="/autos" element={<VehiclesPage />} />
          <Route path="/autos/:id" element={<VehicleDetail />} />
          <Route path="/paquetes/:id" element={<BundleDetail />} />
          <Route path="/insignias" element={<BadgesPage />} />
          <Route path="/notificaciones" element={<ProtectedRoute><Notifications /></ProtectedRoute>} />
          <Route path="/terminos" element={<LegalDocumentPage kind="terminos" />} />
          <Route path="/privacidad" element={<LegalDocumentPage kind="privacidad" />} />
          <Route path="/privacidad/derechos-arco" element={<ArcoRequestPage />} />
          <Route path="/cookies" element={<LegalDocumentPage kind="cookies" />} />
          <Route path="/login" element={<Login />} />
          <Route path="/registro" element={<Register />} />

          <Route path="/carrito" element={<ProtectedRoute><Cart /></ProtectedRoute>} />
          <Route path="/checkout/:checkoutId" element={<ProtectedRoute><Checkout /></ProtectedRoute>} />
          <Route path="/checkout/:checkoutId/resultado" element={<ProtectedRoute><CheckoutResult /></ProtectedRoute>} />
          <Route path="/mis-compras" element={<ProtectedRoute><MyOrders /></ProtectedRoute>} />
          <Route path="/pedidos/:code" element={<ProtectedRoute><OrderDetail /></ProtectedRoute>} />
          <Route path="/ticket/:code" element={<ProtectedRoute><Ticket /></ProtectedRoute>} />

          <Route path="/panel" element={<ProtectedRoute><PanelLayout /></ProtectedRoute>}>
            <Route index element={<PanelHome />} />
            <Route path="piezas" element={<MyParts />} />
            <Route path="publicar" element={<PartWizard />} />
            <Route path="piezas/:id/editar" element={<PartWizard />} />
            <Route path="tiendas" element={<MyStores />} />
            <Route path="direcciones" element={<Addresses />} />
            <Route path="pedidos" element={<Orders />} />
            <Route path="busco" element={<Wanted />} />
            <Route path="busco/:id" element={<WantedDetail />} />
            <Route path="solicitudes" element={<WantedInbox />} />
            {/* Rutas anteriores: ahora todo está en «Pedidos» */}
            <Route path="ventas" element={<Navigate to="/panel/pedidos?vista=ventas" replace />} />
            <Route path="ventas/:code" element={<OrderDetail />} />
            <Route path="entregar/:code" element={<DeliverOrder />} />
            <Route path="ofertas" element={<Navigate to="/panel/piezas" replace />} />
            <Route path="perfil" element={<Profile />} />
            <Route path="favoritos" element={<Favorites />} />
            <Route path="plan" element={<MyPlan />} />
            <Route path="garage" element={<Garage />} />
            <Route path="alertas" element={<Alerts />} />
            <Route path="autos" element={<MyVehicles />} />
            <Route path="autos/publicar" element={<VehicleListingForm />} />
            <Route path="autos/:id/editar" element={<VehicleListingForm />} />
            <Route path="equipo" element={<Team />} />
            <Route path="trabajo" element={<MyWork />} />
            <Route path="pedidos-tienda" element={<Navigate to="/panel/pedidos?vista=tiendas" replace />} />
            <Route path="estadisticas" element={<Stats />} />
            <Route path="importar" element={<ImportParts />} />
            <Route path="paquetes" element={<MyBundles />} />
            <Route path="ventas-directas" element={<DirectSales />} />
            <Route path="anunciarme" element={<Advertise />} />
            <Route path="anuncios" element={<MyAds />} />
          </Route>

          <Route path="/admin" element={<ProtectedRoute role="moderator"><AdminLayout /></ProtectedRoute>}>
            <Route index element={<AdminOverview />} />
            <Route path="usuarios" element={<AdminUsers />} />
            <Route path="tiendas" element={<AdminStores />} />
            <Route path="reportes" element={<AdminReports />} />
            <Route path="calificaciones" element={<AdminReviews />} />
            <Route path="publicidad" element={<AdminBanners />} />
            <Route path="anuncios" element={<AdminAds />} />
            <Route path="ingresos" element={<AdminRevenue />} />
            <Route path="privacidad" element={<AdminArco />} />
          </Route>

          <Route path="/inicio" element={<Navigate to="/" replace />} />
          <Route path="/busco" element={<Navigate to="/panel/busco?nueva" replace />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
        </Suspense>
        </div>
      </main>
      {!bare && <Footer />}
      <LegalGate />
      {!bare && <StorageNotice />}
    </>
  );
}
