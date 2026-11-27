/**
 * Cliente HTTP con manejo automático de JWT:
 * - Agrega el access token a cada petición.
 * - Si el access expira (401), pide uno nuevo con el refresh y reintenta UNA vez.
 * - Si el refresh también falla, cierra la sesión.
 */
import axios from "axios";

export const API_URL = import.meta.env.VITE_API_URL || "/api";
const STORAGE_KEY = "yp_tokens";

export const tokenStore = {
  get() {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY)) || null;
    } catch {
      return null;
    }
  },
  set(tokens) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(tokens));
  },
  clear() {
    localStorage.removeItem(STORAGE_KEY);
  },
};

const api = axios.create({ baseURL: API_URL });

api.interceptors.request.use((config) => {
  const tokens = tokenStore.get();
  if (tokens?.access) config.headers.Authorization = `Bearer ${tokens.access}`;
  return config;
});

let refreshPromise = null;
let onSessionExpired = () => {};
export const setSessionExpiredHandler = (fn) => (onSessionExpired = fn);

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    const tokens = tokenStore.get();
    const isAuthCall = original?.url?.includes("/auth/login") || original?.url?.includes("/auth/refresh");

    if (error.response?.status === 401 && tokens?.refresh && !original._retry && !isAuthCall) {
      original._retry = true;
      try {
        // Un solo refresh aunque fallen varias peticiones a la vez
        refreshPromise =
          refreshPromise ||
          axios.post(`${API_URL}/auth/refresh/`, { refresh: tokens.refresh }).finally(() => {
            refreshPromise = null;
          });
        const { data } = await refreshPromise;
        tokenStore.set({ access: data.access, refresh: data.refresh || tokens.refresh });
        original.headers.Authorization = `Bearer ${data.access}`;
        return api(original);
      } catch (refreshError) {
        tokenStore.clear();
        onSessionExpired();
        return Promise.reject(refreshError);
      }
    }
    return Promise.reject(error);
  }
);

/** Convierte un error de DRF en un mensaje legible. */
export function errorMessage(error, fallback = "Algo salió mal. Intenta de nuevo.") {
  const data = error?.response?.data;
  if (!data) return error?.message === "Network Error" ? "No hay conexión con el servidor." : fallback;
  if (typeof data === "string") return fallback;
  if (data.detail) return data.detail;
  const first = Object.values(data)[0];
  if (Array.isArray(first)) return first[0];
  if (typeof first === "string") return first;
  return fallback;
}

/** Errores por campo { campo: "mensaje" } para formularios. */
export function fieldErrors(error) {
  const data = error?.response?.data;
  if (!data || typeof data !== "object") return {};
  const result = {};
  Object.entries(data).forEach(([key, value]) => {
    result[key] = Array.isArray(value) ? value.join(" ") : String(value);
  });
  return result;
}

export default api;
