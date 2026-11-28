import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useEffect } from "react";
import Navbar, { Footer } from "./components/Navbar";
import { ProtectedRoute } from "./components/common";

import Home from "./pages/Home";
import Search from "./pages/Search";
import PartDetail from "./pages/PartDetail";
import { Login, Register } from "./pages/Auth";
import Cart from "./pages/Cart";
import Checkout from "./pages/Checkout";
import CheckoutResult from "./pages/CheckoutResult";
import MyOrders from "./pages/MyOrders";
import OrderDetail from "./pages/OrderDetail";
import Ticket from "./pages/Ticket";
import StorePage from "./pages/StorePage";
import SellerPage from "./pages/SellerPage";
import StoresDirectory from "./pages/StoresDirectory";
import Pricing from "./pages/Pricing";
import Notifications from "./pages/Notifications";
import VehiclesPage, { VehicleDetail } from "./pages/Vehicles";
import NotFound from "./pages/NotFound";
import { ArcoRequestPage, LegalDocumentPage } from "./pages/Legal";
import LegalGate, { StorageNotice } from "./components/LegalGate";

import PanelLayout from "./pages/panel/PanelLayout";
import PanelHome from "./pages/panel/PanelHome";
import MyParts from "./pages/panel/MyParts";
import PartWizard from "./pages/panel/PartWizard";
import MyStores from "./pages/panel/MyStores";
import Addresses from "./pages/panel/Addresses";
import Sales from "./pages/panel/Sales";
import DeliverOrder from "./pages/panel/DeliverOrder";
import Profile from "./pages/panel/Profile";
import MyOffers from "./pages/panel/MyOffers";
import Favorites from "./pages/panel/Favorites";
import MyPlan from "./pages/panel/MyPlan";
import Garage from "./pages/panel/Garage";
import Alerts from "./pages/panel/Alerts";
import MyVehicles, { VehicleListingForm } from "./pages/panel/MyVehicles";
import Team from "./pages/panel/Team";
import MyWork from "./pages/panel/MyWork";
import StoreOrders from "./pages/panel/StoreOrders";
import Stats from "./pages/panel/Stats";
import ImportParts from "./pages/panel/ImportParts";
import MyBundles from "./pages/panel/MyBundles";
import DirectSales from "./pages/panel/DirectSales";
import Advertise from "./pages/panel/Advertise";
import MyAds from "./pages/panel/MyAds";
import AdminAds from "./pages/admin/AdminAds";
import BundleDetail from "./pages/BundleDetail";
import BadgesPage from "./pages/Badges";

import AdminLayout from "./pages/admin/AdminLayout";
import AdminOverview from "./pages/admin/AdminOverview";
import AdminUsers from "./pages/admin/AdminUsers";
import AdminStores from "./pages/admin/AdminStores";
import AdminReports from "./pages/admin/AdminReports";
import AdminReviews from "./pages/admin/AdminReviews";
import AdminBanners from "./pages/admin/AdminBanners";
import AdminRevenue from "./pages/admin/AdminRevenue";
import AdminArco from "./pages/admin/AdminArco";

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
      {!bare && <Navbar />}
      <main className={bare ? "" : "app-main"}>
        <div className="page-transition" key={pathname.split("/").slice(0, 3).join("/")}>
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
            <Route path="ventas" element={<Sales />} />
            <Route path="ventas/:code" element={<OrderDetail />} />
            <Route path="entregar/:code" element={<DeliverOrder />} />
            <Route path="ofertas" element={<MyOffers />} />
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
            <Route path="pedidos-tienda" element={<StoreOrders />} />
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
            <Route path="ofertas" element={<MyOffers admin />} />
          </Route>

          <Route path="/inicio" element={<Navigate to="/" replace />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
        </div>
      </main>
      {!bare && <Footer />}
      <LegalGate />
      {!bare && <StorageNotice />}
    </>
  );
}
