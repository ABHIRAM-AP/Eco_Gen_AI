import React, { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useTheme } from "./ThemeProvider.jsx";
import { analytics } from "../api.js";

const NAV_ITEMS = [
  { to: "/overview", label: "Overview" },
  { to: "/rankings", label: "Rankings" },
  { to: "/simulator", label: "Simulator" },
  { to: "/policy", label: "Policy" },
  { to: "/optimization", label: "Optimization" },
];

export function Layout({ children }) {
  const { dark, toggle } = useTheme();
  const { pathname } = useLocation();
  const [policyName, setPolicyName] = useState(null);
  const [apiStatus, setApiStatus] = useState("checking");

  useEffect(() => {
    analytics
      .policy()
      .then((p) => {
        setPolicyName(p?.name || "default");
        setApiStatus("connected");
      })
      .catch(() => {
        setPolicyName(null);
        setApiStatus("offline");
      });
  }, []);

  const isActive = (p) => pathname.startsWith(p);

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="sidebar-top">
          <Link className="brand" to="/overview">
            EcoGen-AI
            <span className="brand-mark" aria-hidden="true" />
          </Link>
          <nav className="side-nav" aria-label="Main navigation">
            {NAV_ITEMS.map((item) => (
              <Link
                key={item.to}
                to={item.to}
                className={isActive(item.to) ? "current" : ""}
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </div>

        <div className="sidebar-footer">
          <div className="meta-block">
            <span className="meta-label">Policy Profile:</span>
            <span className="meta-value">{policyName ?? "—"}</span>
          </div>
          <div className="meta-block">
            <span className="meta-label">API Status:</span>
            <span className="meta-value">
              {apiStatus === "connected"
                ? "Live (/analytics)"
                : apiStatus === "offline"
                ? "Unreachable"
                : "Checking…"}
            </span>
          </div>
          <button className="theme-btn" onClick={toggle} type="button">
            {dark ? "Switch to Light" : "Switch to Dark"}
          </button>
        </div>
      </aside>

      <main className="main-area">
        <div className="page-container">{children}</div>
      </main>
    </div>
  );
}
