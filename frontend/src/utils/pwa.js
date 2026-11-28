/**
 * App instalable: registra el service worker (solo en producción) y expone el aviso «Instalar app».
 * Android/Chrome: usa el evento beforeinstallprompt. iPhone: no hay botón; se explican los pasos.
 */
import { useEffect, useState } from "react";

let deferredPrompt = null;
const listeners = new Set();

export function registerPWA() {
  if (typeof window === "undefined") return;
  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault(); // Lo mostramos nosotros en el momento adecuado
    deferredPrompt = event;
    listeners.forEach((fn) => fn());
  });
  window.addEventListener("appinstalled", () => {
    deferredPrompt = null;
    listeners.forEach((fn) => fn());
  });
  if (import.meta.env.PROD && "serviceWorker" in navigator) {
    window.addEventListener("load", () => navigator.serviceWorker.register("/sw.js").catch(() => {}));
  }
}

const isStandalone = () =>
  window.matchMedia?.("(display-mode: standalone)").matches || window.navigator.standalone === true;
const isIOS = () => /iphone|ipad|ipod/i.test(window.navigator.userAgent);

/** { canInstall, ios, installed, install() } */
export function useInstallApp() {
  const [, force] = useState(0);
  useEffect(() => {
    const fn = () => force((n) => n + 1);
    listeners.add(fn);
    return () => listeners.delete(fn);
  }, []);
  const installed = isStandalone();
  return {
    installed,
    canInstall: !installed && !!deferredPrompt,
    ios: !installed && isIOS(),
    install: async () => {
      if (!deferredPrompt) return false;
      deferredPrompt.prompt();
      const { outcome } = await deferredPrompt.userChoice;
      deferredPrompt = null;
      listeners.forEach((fn) => fn());
      return outcome === "accepted";
    },
  };
}
