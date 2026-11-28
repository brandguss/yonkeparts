/** Todas las llamadas a la API agrupadas por módulo. */
import api from "./client";

/** Convierte un objeto en FormData (para subir fotos). Omite null/undefined. */
export function toFormData(values) {
  const fd = new FormData();
  Object.entries(values).forEach(([key, value]) => {
    if (value === undefined || value === null) return;
    if (Array.isArray(value)) value.forEach((v) => fd.append(key, v));
    else fd.append(key, value);
  });
  return fd;
}

export const authApi = {
  login: (login, password) => api.post("/auth/login/", { login, password }).then((r) => r.data),
  register: (payload) => api.post("/auth/register/", payload).then((r) => r.data),
  google: (credential) => api.post("/auth/google/", { credential }).then((r) => r.data),
  logout: (refresh) => api.post("/auth/logout/", { refresh }),
  me: () => api.get("/auth/me/").then((r) => r.data),
  updateMe: (values) => api.patch("/auth/me/", toFormData(values)).then((r) => r.data),
  changePassword: (payload) => api.post("/auth/change-password/", payload).then((r) => r.data),
};

export const addressApi = {
  list: () => api.get("/auth/addresses/").then((r) => r.data),
  create: (payload) => api.post("/auth/addresses/", payload).then((r) => r.data),
  update: (id, payload) => api.patch(`/auth/addresses/${id}/`, payload).then((r) => r.data),
  remove: (id) => api.delete(`/auth/addresses/${id}/`),
};

export const catalogApi = {
  meta: () => api.get("/catalog/meta/").then((r) => r.data),
  home: (params) => api.get("/home/", { params }).then((r) => r.data),
  parts: (params) => api.get("/parts/", { params }).then((r) => r.data),
  part: (id) => api.get(`/parts/${id}/`).then((r) => r.data),
  myParts: (params) => api.get("/parts/mine/", { params }).then((r) => r.data),
  createPart: (values) => api.post("/parts/", toFormData(values)).then((r) => r.data),
  updatePart: (id, values) => api.patch(`/parts/${id}/`, toFormData(values)).then((r) => r.data),
  deletePart: (id) => api.delete(`/parts/${id}/`),
  setStatus: (id, status) => api.post(`/parts/${id}/status/`, { status }).then((r) => r.data),
  deleteImage: (id, imageId) => api.delete(`/parts/${id}/images/${imageId}/`).then((r) => r.data),
};

export const storeApi = {
  list: (params) => api.get("/stores/", { params }).then((r) => r.data),
  get: (slug) => api.get(`/stores/${slug}/`).then((r) => r.data),
  mine: () => api.get("/stores/mine/").then((r) => r.data),
  create: (values) => api.post("/stores/", toFormData(values)).then((r) => r.data),
  update: (slug, values) => api.patch(`/stores/${slug}/`, toFormData(values)).then((r) => r.data),
  remove: (slug) => api.delete(`/stores/${slug}/`),
};

export const cartApi = {
  get: () => api.get("/cart/").then((r) => r.data),
  add: (part, quantity = 1) => api.post("/cart/", { part, quantity }).then((r) => r.data),
  addBundle: (bundle, quantity = 1) => api.post("/cart/", { bundle, quantity }).then((r) => r.data),
  update: (itemId, quantity) => api.patch(`/cart/items/${itemId}/`, { quantity }).then((r) => r.data),
  remove: (itemId) => api.delete(`/cart/items/${itemId}/`).then((r) => r.data),
  clear: () => api.delete("/cart/").then((r) => r.data),
};

export const orderApi = {
  checkout: () => api.post("/checkout/").then((r) => r.data),
  checkoutDetail: (id) => api.get(`/checkout/${id}/`).then((r) => r.data),
  pay: (id, payload) => api.post(`/checkout/${id}/pay/`, payload).then((r) => r.data),
  purchases: (params) => api.get("/orders/", { params }).then((r) => r.data),
  sales: (params) => api.get("/orders/sales/", { params }).then((r) => r.data),
  get: (code) => api.get(`/orders/${code}/`).then((r) => r.data),
  advance: (code) => api.post(`/orders/${code}/advance/`).then((r) => r.data),
  confirmPickup: (code, token) => api.post(`/orders/${code}/confirm-pickup/`, { token }).then((r) => r.data),
  confirmWithCode: (code, pickupCode) =>
    api.post(`/orders/${code}/confirm-pickup/`, { pickup_code: pickupCode }).then((r) => r.data),
  pickupByCode: (pickupCode) => api.post("/orders/pickup-by-code/", { pickup_code: pickupCode }).then((r) => r.data),
  cancel: (code, reason) => api.post(`/orders/${code}/cancel/`, { reason }).then((r) => r.data),
  // Equipos: pedidos de tiendas donde trabajo y asignación
  team: (params) => api.get("/orders/team/", { params }).then((r) => r.data),
  assign: (code, user) => api.post(`/orders/${code}/assign/`, { user }).then((r) => r.data),
  assignees: (code) => api.get(`/orders/${code}/assignees/`).then((r) => r.data),
};

export const teamApi = {
  members: (slug) => api.get(`/team/stores/${slug}/members/`).then((r) => r.data),
  invite: (slug, payload) => api.post(`/team/stores/${slug}/members/`, payload).then((r) => r.data),
  updateMember: (id, payload) => api.patch(`/team/members/${id}/`, payload).then((r) => r.data),
  cancelInvite: (id) => api.delete(`/team/members/${id}/`),
  dashboard: (slug, days = 30) => api.get(`/team/stores/${slug}/dashboard/`, { params: { days } }).then((r) => r.data),
  myWork: () => api.get("/team/my-work/").then((r) => r.data),
  respond: (id, accept) => api.post(`/team/invitations/${id}/respond/`, { accept }).then((r) => r.data),
  leave: (id) => api.post(`/team/memberships/${id}/leave/`).then((r) => r.data),
};

export const offerApi = {
  list: (params) => api.get("/offers/", { params }).then((r) => r.data),
  create: (payload) => api.post("/offers/", payload).then((r) => r.data),
  update: (id, payload) => api.patch(`/offers/${id}/`, payload).then((r) => r.data),
  remove: (id) => api.delete(`/offers/${id}/`),
};

export const reviewApi = {
  list: (part) => api.get("/reviews/", { params: { part } }).then((r) => r.data),
  listBy: (params) => api.get("/reviews/", { params }).then((r) => r.data),
  create: (payload) => api.post("/reviews/", payload).then((r) => r.data),
  update: (id, payload) => api.patch(`/reviews/${id}/`, payload).then((r) => r.data),
  remove: (id) => api.delete(`/reviews/${id}/`),
};

export const reportApi = {
  create: (payload) => api.post("/reports/", payload).then((r) => r.data),
};

export const socialApi = {
  seller: (username) => api.get(`/sellers/${username}/`).then((r) => r.data),
  favorites: () => api.get("/favorites/").then((r) => r.data),
  toggleFavorite: (payload) => api.post("/favorites/toggle/", payload).then((r) => r.data),
};

export const billingApi = {
  plans: () => api.get("/plans/").then((r) => r.data),
  me: () => api.get("/billing/me/").then((r) => r.data),
  subscribe: (payload) => api.post("/billing/subscribe/", payload).then((r) => r.data),
  cancel: () => api.post("/billing/cancel/").then((r) => r.data),
  boost: (payload) => api.post("/billing/boosts/", payload).then((r) => r.data),
  // Facturación (CFDI) de los pagos a YonkeParts
  saveFiscal: (payload) => api.put("/billing/fiscal/", payload).then((r) => r.data),
  deleteFiscal: () => api.delete("/billing/fiscal/"),
  invoice: (chargeId) => api.post(`/billing/charges/${chargeId}/invoice/`).then((r) => r.data),
  downloadInvoice: async (invoiceId, kind) => {
    const res = await api.get(`/billing/invoices/${invoiceId}/${kind}/`, { responseType: "blob" });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = `factura-yonkeparts-${invoiceId}.${kind}`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  },
};

export const legalApi = {
  list: () => api.get("/legal/").then((r) => r.data),
  get: (kind, version) => api.get(`/legal/${kind}/`, { params: { version } }).then((r) => r.data),
  accept: () => api.post("/legal/accept/", { accept: true }).then((r) => r.data),
  me: () => api.get("/legal/me/").then((r) => r.data),
  updateMe: (payload) => api.patch("/legal/me/", payload).then((r) => r.data),
  myData: () => api.get("/legal/my-data/", { responseType: "blob" }).then((r) => r.data),
  arco: (payload) => api.post("/legal/arco/", payload).then((r) => r.data),
};

export const notifApi = {
  list: (params) => api.get("/notifications/", { params }).then((r) => r.data),
  summary: () => api.get("/notifications/summary/").then((r) => r.data),
  read: (ids) => api.post("/notifications/read/", ids ? { ids } : {}).then((r) => r.data),
  preferences: () => api.get("/notifications/preferences/").then((r) => r.data),
  updatePreferences: (payload) => api.patch("/notifications/preferences/", payload).then((r) => r.data),
};

export const alertApi = {
  list: () => api.get("/alerts/").then((r) => r.data),
  create: (payload) => api.post("/alerts/", payload).then((r) => r.data),
  update: (id, payload) => api.patch(`/alerts/${id}/`, payload).then((r) => r.data),
  remove: (id) => api.delete(`/alerts/${id}/`),
};

export const garageApi = {
  list: () => api.get("/garage/").then((r) => r.data),
  create: (values) => api.post("/garage/", toFormData(values)).then((r) => r.data),
  update: (id, values) => api.patch(`/garage/${id}/`, toFormData(values)).then((r) => r.data),
  remove: (id) => api.delete(`/garage/${id}/`),
  primary: (id) => api.post(`/garage/${id}/primary/`).then((r) => r.data),
};

export const vehicleApi = {
  meta: () => api.get("/vehicles/meta/").then((r) => r.data),
  list: (params) => api.get("/vehicles/", { params }).then((r) => r.data),
  get: (id) => api.get(`/vehicles/${id}/`).then((r) => r.data),
  mine: (params) => api.get("/vehicles/mine/", { params }).then((r) => r.data),
  create: (values) => api.post("/vehicles/", toFormData(values)).then((r) => r.data),
  update: (id, values) => api.patch(`/vehicles/${id}/`, toFormData(values)).then((r) => r.data),
  remove: (id) => api.delete(`/vehicles/${id}/`),
  setStatus: (id, status) => api.post(`/vehicles/${id}/status/`, { status }).then((r) => r.data),
  deleteImage: (id, imageId) => api.delete(`/vehicles/${id}/images/${imageId}/`).then((r) => r.data),
};

export const panelApi = {
  arco: (params) => api.get("/panel/arco/", { params }).then((r) => r.data),
  respondArco: (id, payload) => api.post(`/panel/arco/${id}/respond/`, payload).then((r) => r.data),
  revenue: (days = 30) => api.get("/panel/revenue/", { params: { days } }).then((r) => r.data),
  stats: () => api.get("/panel/stats/").then((r) => r.data),
  users: (params) => api.get("/panel/users/", { params }).then((r) => r.data),
  updateUser: (id, payload) => api.patch(`/panel/users/${id}/`, payload).then((r) => r.data),
  stores: (params) => api.get("/panel/stores/", { params }).then((r) => r.data),
  updateStore: (id, payload) => api.patch(`/panel/stores/${id}/`, payload).then((r) => r.data),
  reports: (params) => api.get("/panel/reports/", { params }).then((r) => r.data),
  resolveReport: (id, payload) => api.post(`/panel/reports/${id}/resolve/`, payload).then((r) => r.data),
  reviews: (params) => api.get("/panel/reviews/", { params }).then((r) => r.data),
  updateReview: (id, payload) => api.patch(`/panel/reviews/${id}/`, payload).then((r) => r.data),
  deleteReview: (id) => api.delete(`/panel/reviews/${id}/`),
  banners: () => api.get("/panel/banners/").then((r) => r.data),
  createBanner: (values) => api.post("/panel/banners/", toFormData(values)).then((r) => r.data),
  updateBanner: (id, values) => api.patch(`/panel/banners/${id}/`, toFormData(values)).then((r) => r.data),
  deleteBanner: (id) => api.delete(`/panel/banners/${id}/`),
  orders: (params) => api.get("/panel/orders/", { params }).then((r) => r.data),
};

// Modelo de anuncios: contactos, estadísticas, carga masiva y banners
export const leadApi = {
  // Se envía sin esperar respuesta: nunca debe frenar el clic del usuario
  track: (kind, target) => api.post("/leads/", { kind, ...target }).catch(() => {}),
  stats: (params) => api.get("/leads/stats/", { params }).then((r) => r.data),
  bannerClick: (id) => api.post(`/banners/${id}/click/`).catch(() => {}),
};

export const importApi = {
  templateUrl: () => `${api.defaults.baseURL}/parts/import/`,
  template: () => api.get("/parts/import/", { responseType: "blob" }).then((r) => r.data),
  upload: ({ file, store, address, preview }) => {
    const data = new FormData();
    data.append("file", file);
    if (store) data.append("store", store);
    if (address) data.append("address", address);
    if (preview) data.append("preview", "1");
    return api.post("/parts/import/", data).then((r) => r.data);
  },
};

// Paquetes de piezas (descuentan la existencia de cada pieza al venderse)
export const bundleApi = {
  list: (params) => api.get("/bundles/", { params }).then((r) => r.data),
  get: (id) => api.get(`/bundles/${id}/`).then((r) => r.data),
  mine: () => api.get("/bundles/mine/").then((r) => r.data),
  create: (payload) => api.post("/bundles/", payload).then((r) => r.data),
  update: (id, payload) => api.patch(`/bundles/${id}/`, payload).then((r) => r.data),
  remove: (id) => api.delete(`/bundles/${id}/`),
};

// Inventario al día: ventas por fuera (trato directo) y confirmación de disponibilidad
export const directSaleApi = {
  list: (params) => api.get("/direct-sales/", { params }).then((r) => r.data),
  create: (payload) => api.post("/direct-sales/", payload).then((r) => r.data),
  undo: (id) => api.post(`/direct-sales/${id}/undo/`).then((r) => r.data),
  toConfirm: () => api.get("/direct-sales/to-confirm/").then((r) => r.data),
  respond: (id, accept) => api.post(`/direct-sales/${id}/respond/`, { accept }).then((r) => r.data),
  stillAvailable: (partId) => api.post(`/parts/${partId}/still-available/`).then((r) => r.data),
};

// Publicidad de vendedores (banner del carrusel y cuadros patrocinados del inicio)
export const adApi = {
  options: () => api.get("/ads/options/").then((r) => r.data),
  // "ad_format" y no "format": DRF reserva ?format= para elegir JSON/HTML
  availability: (format, city) => api.get("/ads/availability/", { params: { ad_format: format, city } }).then((r) => r.data),
  quote: (format, weeks, city) => api.post("/ads/quote/", { format, weeks, city }).then((r) => r.data),
  create: (data) => {
    const form = new FormData();
    Object.entries(data).forEach(([k, v]) => v !== undefined && v !== null && form.append(k, Array.isArray(v) ? v.join(",") : v));
    return api.post("/ads/campaigns/", form).then((r) => r.data);
  },
  mine: () => api.get("/ads/campaigns/").then((r) => r.data),
  update: (id, data) => {
    const form = new FormData();
    Object.entries(data).forEach(([k, v]) => v !== undefined && v !== null && form.append(k, v));
    return api.patch(`/ads/campaigns/${id}/`, form).then((r) => r.data);
  },
  cancel: (id) => api.post(`/ads/campaigns/${id}/cancel/`).then((r) => r.data),
  click: (id) => api.post(`/ads/${id}/click/`).catch(() => {}),
  // Vistas reales: anuncios que sí aparecieron en pantalla (utils/impressions.js)
  impressions: (payload) => api.post("/ads/impressions/", payload).catch(() => {}),
  // Admin
  review: (params) => api.get("/panel/ads/", { params }).then((r) => r.data),
  decide: (id, approve, reason = "") => api.post(`/panel/ads/${id}/review/`, { approve, reason }).then((r) => r.data),
  calendar: (city) => api.get("/panel/ads/calendar/", { params: { city } }).then((r) => r.data),
  setTier: (city, tier) => api.post(`/panel/ads/cities/${city}/tier/`, { tier }).then((r) => r.data),
};

// «Busco esta pieza»: el comprador pide y los yonkes de su zona responden con precio
export const wantedApi = {
  mine: () => api.get("/wanted/").then((r) => r.data),
  get: (id) => api.get(`/wanted/${id}/`).then((r) => r.data),
  create: (data) => {
    const form = new FormData();
    Object.entries(data).forEach(([k, v]) => v !== undefined && v !== null && v !== "" && form.append(k, v));
    return api.post("/wanted/", form).then((r) => r.data);
  },
  close: (id, found) => api.post(`/wanted/${id}/close/`, { found }).then((r) => r.data),
  choose: (id, response) => api.post(`/wanted/${id}/choose/`, { response }).then((r) => r.data),
  inbox: (params) => api.get("/wanted/inbox/", { params }).then((r) => r.data),
  respond: (id, payload) => api.post(`/wanted/${id}/respond/`, payload).then((r) => r.data),
};
