import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { authMe, devLogin, logout as apiLogout, type AuthState } from "../api/account";

type Auth = {
  state: AuthState | null;
  /** Lỗi trả về từ Google (?auth_error=...) — hiển thị một lần ở thanh tài khoản. */
  loginError: string | null;
  refresh: () => Promise<void>;
  loginDev: (name: string) => Promise<void>;
  logout: () => Promise<void>;
};

const GUEST: AuthState = { user: null, google_enabled: false, dev_login_enabled: false, retention_days: 90 };
const AuthContext = createContext<Auth>({
  state: GUEST, loginError: null, refresh: async () => {}, loginDev: async () => {}, logout: async () => {},
});

const LOGIN_ERRORS: Record<string, string> = {
  cancelled: "Bạn đã hủy đăng nhập Google.",
  state: "Phiên đăng nhập đã hết hạn. Hãy thử lại.",
  google: "Google chưa xác nhận được tài khoản. Hãy thử lại.",
  not_configured: "Máy chủ chưa bật đăng nhập Google.",
};

// Chế độ khách là mặc định (ADR 0004): lỗi khi hỏi /auth/me chỉ làm giao diện coi như chưa đăng nhập.
export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState | null>(null);
  const [loginError, setLoginError] = useState<string | null>(null);
  const refresh = useCallback(async () => {
    try { setState(await authMe()); } catch { setState(GUEST); }
  }, []);
  useEffect(() => {
    void refresh();
    const params = new URLSearchParams(window.location.search);
    const code = params.get("auth_error");
    if (code) {
      setLoginError(LOGIN_ERRORS[code] ?? "Đăng nhập chưa thành công. Hãy thử lại.");
      params.delete("auth_error");
      const query = params.toString();
      window.history.replaceState(null, "", window.location.pathname + (query ? `?${query}` : ""));
    }
  }, [refresh]);
  const value: Auth = {
    state, loginError, refresh,
    loginDev: async name => { setState(await devLogin(name)); setLoginError(null); },
    logout: async () => { try { await apiLogout(); } finally { await refresh(); } },
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
