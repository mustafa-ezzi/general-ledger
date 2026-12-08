import { createContext, useContext, useEffect, useState } from "react";
import { api, clearToken, hasToken, saveToken } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!hasToken()) {
      setReady(true);
      return;
    }
    let live = true;
    api("/auth/me/")
      .then((data) => {
        if (live) setUser(data);
      })
      .catch(() => {
        clearToken();
        if (live) setUser(null);
      })
      .finally(() => {
        if (live) setReady(true);
      });
    return () => {
      live = false;
    };
  }, []);

  async function login(username, password) {
    const data = await api("/auth/login/", { method: "POST", body: { username, password } });
    saveToken(data.token);
    setUser({ username: data.username, name: data.name });
  }

  async function logout() {
    try {
      await api("/auth/logout/", { method: "POST" });
    } catch {
      /* The local session still ends. */
    }
    clearToken();
    setUser(null);
  }

  return <AuthContext.Provider value={{ user, ready, login, logout }}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
