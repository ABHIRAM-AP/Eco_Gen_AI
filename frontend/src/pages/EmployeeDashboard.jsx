import React, { useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { analytics, ingest } from "../api.js";
import {
  fmtEnergy,
  fmtCarbon,
  fmtCost,
  fmtNum,
  fmtDate,
  fmtDateTime,
  fmtShortDate,
  downloadCsv,
} from "../utils/format.js";
import { Line } from "react-chartjs-2";
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Tooltip,
  Filler,
} from "chart.js";

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Tooltip, Filler);

const State = ({ title, children }) => (
  <div className="state">
    <div className="title">{title}</div>
    {children}
  </div>
);

export default function EmployeeDashboard() {
  const navigate = useNavigate();
  const location = useLocation();
  const [user, setUser] = useState(null);
  const [summary, setSummary] = useState(null);
  const [trend, setTrend] = useState(null);
  const [events, setEvents] = useState(null);
  const [trendLimit, setTrendLimit] = useState(200);
  const [recommendations, setRecommendations] = useState([]);
  const [err, setErr] = useState(null);
  const [loading, setLoading] = useState(true);

  // Check authentication on mount
  useEffect(() => {
    const token = localStorage.getItem("token");
    const storedUser = localStorage.getItem("user");

    if (!token || !storedUser) {
      navigate("/", { replace: true });
      return;
    }

    const parsedUser = JSON.parse(storedUser);
    setUser(parsedUser);

    if (parsedUser.role !== "employee") {
      navigate("/", { replace: true });
    }
  }, [navigate]);

  const loadAll = async (limit = trendLimit, userId = user?.user_id) => {
    if (!userId) return;
    setLoading(true);
    setErr(null);
    try {
      const [s, t, e] = await Promise.all([
        analytics.summary({ user_id: userId }).catch(() => null),
        analytics.carbonTrend({ limit, user_id: userId }).catch(() => []),
        ingest.events({ limit: 15, user_id: userId }).catch(() => []),
      ]);
      setSummary(s);
      setTrend(t);
      setEvents(e);
    } catch (e) {
      setErr(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!user?.user_id) return;
    loadAll(trendLimit, user.user_id);
  }, [trendLimit, user?.user_id]);

  // Load recommendations
  useEffect(() => {
    if (!user) return;

    const loadRecommendations = async () => {
      try {
        // Load user's events and generate recommendations
        const userEvents = await ingest.events({ limit: 100 });
        setRecommendations([]); // Will be populated by recommendations logic
      } catch (e) {
        // Silently fail - recommendations are optional
      }
    };
    loadRecommendations();
  }, [user]);

  const handleLogout = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    navigate("/");
  };

  const lineColor = localStorage.getItem("eco-theme") === "dark" ? "#86c79a" : "#12331e";
  const gridColor = localStorage.getItem("eco-theme") === "dark" ? "#2b3028" : "#e3dfd5";
  const tickColor = localStorage.getItem("eco-theme") === "dark" ? "#939085" : "#6f6b61";
  const avgColor = localStorage.getItem("eco-theme") === "dark" ? "#8e8c82" : "#78746a";

  const rangeLabel =
    summary?.date_range_start && summary?.date_range_end
      ? `${fmtDate(summary.date_range_start)} – ${fmtDate(summary.date_range_end)}`
      : "All Logged Events";

  return (
    <div>
      {/* Main Content */}
      <div className="page-header">
        <div>
          <h1 className="page-title">My GPU Dashboard</h1>
          <p style={{ color: "var(--muted)", fontSize: "0.9rem", margin: 0 }}>
            {user?.first_name || "Employee"}'s Carbon & Energy Analytics
          </p>
        </div>
      </div>

        {err && <div className="error-banner">Error: {err}</div>}

        {/* KPI Strip */}
        <section className="kpi-strip">
          <div className="kpi-cell">
            <div className="kpi-label">Total GPU Energy</div>
            <div className="kpi-value">
              {summary ? fmtEnergy(summary.total_energy_kwh) : "—"}
              <span className="kpi-unit">kWh</span>
            </div>
            <div className="kpi-sub">
              {summary ? (
                <>
                  <span>Avg {fmtEnergy(summary.avg_energy_kwh_per_event * 1000)} Wh/event</span>
                  <span>·</span>
                  <span>{summary.total_events?.toLocaleString() || 0} events</span>
                </>
              ) : (
                <span>{loading ? "Loading…" : "No data"}</span>
              )}
            </div>
          </div>

          <div className="kpi-cell">
            <div className="kpi-label">Total Carbon Footprint</div>
            <div className="kpi-value">
              {summary ? fmtCarbon(summary.total_carbon_gco2eq) : "—"}
              <span className="kpi-unit">gCO2e</span>
            </div>
            <div className="kpi-sub">
              {summary ? (
                <span>Avg {fmtCarbon(summary.avg_carbon_gco2eq_per_event)} gCO2e/event</span>
              ) : (
                <span>{loading ? "Loading…" : "No data"}</span>
              )}
            </div>
          </div>

          <div className="kpi-cell">
            <div className="kpi-label">Total Cost</div>
            <div className="kpi-value">
              {summary ? (
                summary.total_cost_usd != null
                  ? fmtCost(summary.total_cost_usd)
                  : summary.total_tokens_processed != null
                  ? summary.total_tokens_processed.toLocaleString()
                  : "—"
              ) : "—"}
              <span className="kpi-unit">
                {summary
                  ? summary.total_cost_usd != null
                    ? "USD"
                    : summary.total_tokens_processed != null
                    ? "tokens"
                    : ""
                  : ""}
              </span>
            </div>
            <div className="kpi-sub">
              {summary ? (
                <span>{summary.total_tokens_processed?.toLocaleString() || 0} tokens</span>
              ) : (
                <span>{loading ? "Loading…" : "No data"}</span>
              )}
            </div>
          </div>
        </section>

        {/* Carbon Trend Chart */}
        <section className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">Carbon Intensity Trend</h2>
              <p className="card-subtitle">
                {rangeLabel}
              </p>
            </div>
            <select
              className="ctrl"
              aria-label="Trend window"
              value={trendLimit}
              onChange={(e) => setTrendLimit(Number(e.target.value))}
            >
              <option value={50}>Last 50 Points</option>
              <option value={200}>Last 200 Points</option>
              <option value={500}>Last 500 Points</option>
            </select>
          </div>

          <div className="chart-box">
            {trend && trend.length > 0 ? (
              <Line
                data={{
                  labels: trend.map((p) => fmtShortDate(p.timestamp)),
                  datasets: [
                    {
                      label: "Carbon Intensity (gCO2e/kWh)",
                      data: trend.map((p) => p.carbon_intensity_gco2_per_kwh),
                      borderColor: lineColor,
                      borderWidth: 1.8,
                      pointRadius: trend.length > 60 ? 0 : 2.5,
                      pointHoverRadius: 4,
                      pointBackgroundColor: lineColor,
                      fill: false,
                      tension: 0.2,
                    },
                  ],
                }}
                options={{
                  responsive: true,
                  maintainAspectRatio: false,
                  interaction: { mode: "index", intersect: false },
                  plugins: {
                    legend: { display: false },
                    tooltip: {
                      backgroundColor: localStorage.getItem("eco-theme") === "dark" ? "#1d201b" : "#12331e",
                      titleColor: "#ffffff",
                      bodyColor: "#e8eee9",
                      padding: 10,
                      cornerRadius: 2,
                    },
                  },
                  scales: {
                    y: {
                      beginAtZero: true,
                      grid: { color: gridColor },
                      border: { display: false },
                      ticks: { color: tickColor, font: { size: 11 } },
                    },
                    x: {
                      grid: { display: false },
                      border: { color: gridColor },
                      ticks: {
                        color: tickColor,
                        font: { size: 11 },
                        maxTicksLimit: 8,
                        maxRotation: 0,
                      },
                    },
                  },
                }}
              />
            ) : loading ? (
              <State title="Loading trend…" />
            ) : (
              <State title="No trend data">No events with carbon intensity found.</State>
            )}
          </div>
        </section>

        {/* Recent Events */}
        <section className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">Recent GPU Events</h2>
              <p className="card-subtitle">
                Latest inference events from /ingest/events
              </p>
            </div>
            <button type="button" onClick={() => loadAll(trendLimit)} disabled={loading}>
              {loading ? "Refreshing…" : "Refresh"}
            </button>
          </div>

          <div className="table-wrap">
            {events && events.length > 0 ? (
              <table>
                <thead>
                  <tr>
                    <th>Event</th>
                    <th>Model</th>
                    <th>Task</th>
                    <th>Region</th>
                    <th className="num">Runtime</th>
                    <th className="num">Power</th>
                    <th className="num">Timestamp</th>
                  </tr>
                </thead>
                <tbody>
                  {events.map((e) => (
                    <tr key={e.id}>
                      <td>#{e.id}</td>
                      <td>{e.model_name}</td>
                      <td>{e.task_type || "—"}</td>
                      <td>{e.region || "—"}</td>
                      <td className="num">{fmtNum(e.runtime_sec, 3)} s</td>
                      <td className="num">
                        {e.power_draw_watts != null ? `${fmtNum(e.power_draw_watts, 1)} W` : "—"}
                      </td>
                      <td className="num">{fmtDateTime(e.timestamp)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : loading ? (
              <State title="Loading events…" />
            ) : (
              <State title="No events logged" />
            )}
          </div>
        </section>
    </div>
  );
}