import { create } from "zustand";
import { api } from "./i18n";

// Login state (security spec). "checking" until GET /api/auth/status answers.
export type AuthState = "checking" | "login" | "ok";

interface AuthStore {
  state: AuthState;
  required: boolean; // false when the server runs without a password (local only)
  check: () => Promise<void>;
  login: (password: string) => Promise<string | null>; // null = ok, else the error to show
  logout: () => Promise<void>;
}

export const useAuth = create<AuthStore>()((set) => ({
  state: "checking",
  required: false,
  check: async () => {
    try {
      const r = await api("/api/auth/status");
      const s = (await r.json()) as { required: boolean; authenticated: boolean };
      set({ required: s.required, state: s.authenticated ? "ok" : "login" });
    } catch {
      // Backend unreachable: let the app load; /live will keep retrying.
      set({ state: "ok" });
    }
  },
  login: async (password) => {
    const r = await api("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password }),
    });
    if (r.ok) {
      set({ state: "ok" });
      return null;
    }
    const body = (await r.json().catch(() => null)) as { detail?: string } | null;
    return body?.detail ?? `HTTP ${r.status}`;
  },
  logout: async () => {
    await api("/api/logout", { method: "POST" }).catch(() => {});
    set({ state: "login" });
  },
}));
