import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { errorMessage } from "../api/client";
import { cartApi } from "../api/services";
import { useAuth } from "./AuthContext";
import { useToast } from "./ToastContext";

const CartContext = createContext(null);
const EMPTY = { items: [], count: 0, total: "0" };

/** El carrito vive en el servidor (se conserva entre dispositivos). */
export function CartProvider({ children }) {
  const { user } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const [cart, setCart] = useState(EMPTY);
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    if (!user) return setCart(EMPTY);
    try {
      setCart(await cartApi.get());
    } catch {
      setCart(EMPTY);
    }
  }, [user]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const run = async (fn, successMessage, sound) => {
    setBusy(true);
    try {
      const data = await fn();
      setCart(data);
      if (successMessage) toast.success(successMessage, sound);
      return true;
    } catch (err) {
      toast.error(errorMessage(err));
      return false;
    } finally {
      setBusy(false);
    }
  };

  const add = (partId, quantity = 1) => {
    if (!user) {
      toast.info("Inicia sesión para agregar piezas al carrito.");
      navigate("/login", { state: { from: window.location.pathname } });
      return Promise.resolve(false);
    }
    return run(() => cartApi.add(partId, quantity), "Pieza agregada al carrito.", "cart");
  };

  const addBundle = (bundleId, quantity = 1) => {
    if (!user) {
      toast.info("Inicia sesión para agregar paquetes al carrito.");
      navigate("/login", { state: { from: window.location.pathname } });
      return Promise.resolve(false);
    }
    return run(() => cartApi.addBundle(bundleId, quantity), "Paquete agregado al carrito.", "cart");
  };

  return (
    <CartContext.Provider
      value={{
        cart,
        busy,
        refresh,
        add,
        addBundle,
        update: (id, q) => run(() => cartApi.update(id, q)),
        remove: (id) => run(() => cartApi.remove(id), "Pieza quitada del carrito."),
        clear: () => run(() => cartApi.clear()),
      }}
    >
      {children}
    </CartContext.Provider>
  );
}

export const useCart = () => useContext(CartContext);
