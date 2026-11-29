import { useState } from "react";
import { useAuth } from "./auth";
import { useT } from "./i18n";

// Shown instead of the app until the operator logs in (security spec).
export function Login() {
  const t = useT();
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <div className="login">
      <form
        onSubmit={(e) => {
          e.preventDefault();
          setBusy(true);
          setError(null);
          void useAuth
            .getState()
            .login(password)
            .then((err) => setError(err))
            .finally(() => setBusy(false));
        }}
      >
        <strong>MINI-COP</strong>
        <label>
          {t("login.password")}
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoFocus required autoComplete="current-password" />
        </label>
        {error && <p className="note error">{error}</p>}
        <button type="submit" className="home-button" disabled={busy || !password}>
          {t("login.submit")}
        </button>
      </form>
    </div>
  );
}
