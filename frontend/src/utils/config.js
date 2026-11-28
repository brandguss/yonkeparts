/**
 * Configuración pública del sitio (/api/config/): interruptor del Pago protegido y precios fijos.
 * Se pide una sola vez y se comparte entre pantallas.
 */
import { useEffect, useState } from "react";
import api from "../api/client";

let cached = null;
let pending = null;

function load() {
  if (!pending) {
    pending = api
      .get("/config/")
      .then((r) => (cached = r.data))
      .catch(() => (cached = { protected_payment: false }));
  }
  return pending;
}

/** null mientras carga; después { protected_payment, protected_fee_percent, ... } */
export function useSiteConfig() {
  const [config, setConfig] = useState(cached);
  useEffect(() => {
    if (!cached) load().then(setConfig);
  }, []);
  return config;
}

/** true solo si el Pago protegido está activo en el sitio. */
export function useProtectedPayment() {
  return Boolean(useSiteConfig()?.protected_payment);
}
