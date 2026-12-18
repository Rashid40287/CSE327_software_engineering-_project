import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, tokenStore } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!tokenStore.get()) { setReady(true); return; }
    api.me().then(setUser).catch(() => tokenStore.clear()).finally(() => setReady(true));
  }, []);

  const signIn = useCallback(async (email, password) => {
    const { token, user } = await api.login({ email, password });
    tokenStore.set(token);
    setUser(user);
    return user;
  }, []);

  const signUp = useCallback(async (fields) => {
    const { token, user } = await api.register(fields);
    tokenStore.set(token);
    setUser(user);
    return user;
  }, []);

  const signOut = useCallback(async () => {
    try { await api.logout(); } catch { /* token may already be invalid */ }
    tokenStore.clear();
    setUser(null);
  }, []);

  const forget = useCallback(() => { tokenStore.clear(); setUser(null); }, []);
  const replaceToken = useCallback((token) => tokenStore.set(token), []);

  return (
    <AuthContext.Provider value={{ user, setUser, ready, signIn, signUp, signOut, forget, replaceToken,
      isAdmin: Boolean(user?.is_staff) }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
