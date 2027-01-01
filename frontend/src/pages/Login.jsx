import React, { useState } from "react";
import { useNavigate } from "react-router-dom";

export default function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState(null);
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setErr(null);

    try {
      const params = new URLSearchParams();
      params.append("email", email);
      params.append("password", password);

      const response = await fetch("/auth/login?" + params.toString(), {
        method: "POST",
        headers: { "Accept": "application/json" },
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Login failed");
      }

      const data = await response.json();

      // Store token and user info in localStorage
      localStorage.setItem("token", data.access_token);
      localStorage.setItem("user", JSON.stringify({
        email: email,
        role: data.role,
        company_id: data.company_id,
        user_id: data.user_id
      }));

      // Redirect based on role
      if (data.role === "admin") {
        navigate("/admin", { replace: true });
      } else {
        navigate("/employee", { replace: true });
      }
    } catch (e) {
      setErr(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="shell" style={{ minHeight: "100vh", alignItems: "center", justifyContent: "center" }}>
      <main className="main-area" style={{ maxWidth: "400px", margin: "0 auto", textAlign: "center" }}>
        <div style={{ textAlign: "center", marginBottom: "2rem" }}>
          <h1 style={{ fontSize: "2rem", fontWeight: "700", marginBottom: "0.5rem" }}>EcoGen-AI</h1>
          <p style={{ color: "var(--muted)", fontSize: "0.95rem" }}>GPU Energy & Carbon Monitoring Platform</p>
        </div>

        <div className="card">
          <h2 style={{ fontSize: "1.3rem", fontWeight: "600", marginBottom: "1.25rem" }}>Sign In</h2>

          {err && <div className="error-banner">{err}</div>}

          <form onSubmit={submit}>
            <div style={{ marginBottom: "1rem" }}>
              <label htmlFor="login-email" style={{ display: "block", marginBottom: "0.4rem", fontSize: "0.82rem", fontWeight: "500" }}>
                Email
              </label>
              <input
                id="login-email"
                type="email"
                className="ctrl"
                placeholder="you@company.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                autoComplete="email"
                disabled={loading}
              />
            </div>

            <div style={{ marginBottom: "1.25rem" }}>
              <label htmlFor="login-password" style={{ display: "block", marginBottom: "0.4rem", fontSize: "0.82rem", fontWeight: "500" }}>
                Password
              </label>
              <input
                id="login-password"
                type="password"
                className="ctrl"
                placeholder="Enter password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                autoComplete="current-password"
                disabled={loading}
              />
            </div>

            <button type="submit" className="primary" style={{ width: "100%" }} disabled={loading}>
              {loading ? "Signing in…" : "Sign In"}
            </button>
          </form>

          <div style={{ marginTop: "1.5rem", paddingBottom: "1rem" }}>
            <p style={{ fontSize: "0.85rem", color: "var(--muted)", margin: 0 }}>
              <strong>Demo Credentials:</strong>
            </p>
            <p style={{ fontSize: "0.8rem", marginTop: "0.35rem", color: "var(--ink-2)" }}>
              Admin: <code>admin@ecogen.ai / admin123</code>
            </p>
            <p style={{ fontSize: "0.8rem", marginTop: "0.2rem", color: "var(--ink-2)" }}>
              Employee: <code>john.doe@ecogen.ai / john123</code>
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}