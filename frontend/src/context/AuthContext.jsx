import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { setSessionExpiredHandler, tokenStore } from "../api/client";
import { authApi } from "../api/services";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadUser = useCallback(async () => {
    if (!tokenStore.get()) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      setUser(await authApi.me());
    } catch {
      tokenStore.clear();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setSessionExpiredHandler(() => setUser(null));
    loadUser();
  }, [loadUser]);

  // Las pestañas del mismo navegador (y todas las ventanas privadas juntas) comparten la sesión.
  // Si en otra pestaña inician sesión con otra cuenta o la cierran, esta pestaña se actualiza
  // para no mostrar un usuario mientras las peticiones van con otro.
  useEffect(() => {
    const onStorage = (e) => {
      if (e.key === "yp_tokens") loadUser();
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, [loadUser]);

  /** Guarda tokens + usuario devueltos por login/registro/google. */
  const startSession = (data) => {
    tokenStore.set(data.tokens);
    setUser(data.user);
    return data.user;
  };

  const login = async (login, password) => startSession(await authApi.login(login, password));
  const register = async (payload) => startSession(await authApi.register(payload));
  const loginWithGoogle = async (credential) => startSession(await authApi.google(credential));

  const logout = async () => {
    const tokens = tokenStore.get();
    try {
      if (tokens?.refresh) await authApi.logout(tokens.refresh);
    } catch {
      /* Si falla, igual cerramos sesión localmente */
    }
    tokenStore.clear();
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{ user, setUser, loading, login, register, loginWithGoogle, logout, refreshUser: loadUser }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
