import React, { useEffect, useMemo, useState } from "react";
import { analytics, ingest } from "../api.js";
import { useTheme } from "../components/ThemeProvider.jsx";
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

export default function Overview() {
  const { dark } = useTheme();
  const [summary, setSummary] = useState(null);
  const [trend, setTrend] = useState(null);
  const [models, setModels] = useState(null);
  const [depts, setDepts] = useState(null);
  const [events, setEvents] = useState(null);
  const [trendLimit, setTrendLimit] = useState(200);
  const [tableTab, setTableTab] = useState("departments");
  const [err, setErr] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadAll = async (limit = trendLimit) => {
    setLoading(true);
    setErr(null);
    try {
      const [s, t, m, d, e] = await Promise.all([
        analytics.summary(),
        analytics.carbonTrend({ limit }).catch(() => []),
        analytics.byModel({ limit: 20 }).catch(() => []),
        analytics.byDepartment().catch(() => []),
        ingest.events({ limit: 15 }).catch(() => []),
      ]);
      setSummary(s);
      setTrend(t);
      setModels(m);
      setDepts(d);
      setEvents(e);
    } catch (e) {
      setErr(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll(trendLimit);
  }, [trendLimit]);

  const topModels = useMemo(() => {
    if (!models || models.length === 0) return [];
    const sorted = [...models].sort((a, b) => b.total_carbon_gco2eq - a.total_carbon_gco2eq);
    const total = sorted.reduce((acc, m) => acc + (m.total_carbon_gco2eq || 0), 0);
    return sorted.slice(0, 5).map((m) => ({
      ...m,
      sharePct: total > 0 ? (m.total_carbon_gco2eq / total) * 100 : 0,
    }));
  }, [models]);

  const avgIntensity = useMemo(() => {
    if (summary?.avg_carbon_intensity_gco2_per_kwh != null) {
      return summary.avg_carbon_intensity_gco2_per_kwh;
    }
    if (!trend || trend.length === 0) return null;
    const sum = trend.reduce((acc, p) => acc + p.carbon_intensity_gco2_per_kwh, 0);
    return sum / trend.length;
  }, [summary, trend]);

  const lineColor = dark ? "#86c79a" : "#12331e";
  const gridColor = dark ? "#2b3028" : "#e3dfd5";
  const tickColor = dark ? "#939085" : "#6f6b61";
  const avgColor = dark ? "#8e8c82" : "#78746a";

  const exportReport = () => {
    if (tableTab === "departments" && depts?.length) {
      downloadCsv(
        "ecogen-departments.csv",
        ["Department", "Events", "Total Energy (kWh)", "Total Carbon (gCO2e)", "Total Cost (USD)", "Avg Carbon/Event", "Carbon Share (%)"],
        depts.map((d) => [
          d.department,
          d.event_count,
          d.total_energy_kwh,
          d.total_carbon_gco2eq,
          d.total_cost_usd ?? "",
          d.avg_carbon_per_event_gco2eq,
          d.carbon_share_pct ?? "",
        ])
      );
    } else if (events?.length) {
      downloadCsv(
        "ecogen-events.csv",
        ["Event ID", "Model", "Task", "Runtime (s)", "Power (W)", "Carbon Intensity", "Region", "Timestamp"],
        events.map((e) => [
          e.id,
          e.model_name,
          e.task_type,
          e.runtime_sec,
          e.power_draw_watts ?? "",
          e.carbon_intensity ?? "",
          e.region ?? "",
          e.timestamp,
        ])
      );
    }
  };

  const rangeLabel =
    summary?.date_range_start && summary?.date_range_end
      ? `${fmtDate(summary.date_range_start)} – ${fmtDate(summary.date_range_end)}`
      : "All Logged Events";

  const tier1Share =
    summary && summary.total_events > 0
      ? Math.round((summary.tier1_event_count / summary.total_events) * 100)
      : null;

  return (
    <>
      <div className="breadcrumb">
        EcoGen-AI / <strong>Overview</strong>
      </div>

      <div className="page-header">
        <h1 className="page-title">AI Inference Impact Dashboard</h1>
        <div className="header-actions">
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
          <button type="button" onClick={() => loadAll(trendLimit)} disabled={loading}>
            {loading ? "Refreshing…" : "Refresh"}
          </button>
          <button
            type="button"
            onClick={exportReport}
            disabled={!depts?.length && !events?.length}
          >
            Export Report
          </button>
        </div>
      </div>

      {err && <div className="error-banner">API error: {err}</div>}

      {/* Joined 3-column KPI strip */}
      <section className="kpi-strip" aria-label="Platform totals">
        <div className="kpi-cell">
          <div className="kpi-label">Total Inference Energy</div>
          <div className="kpi-value">
            {summary ? fmtEnergy(summary.total_energy_kwh) : "—"}
            <span className="kpi-unit">kWh</span>
          </div>
          <div className="kpi-sub">
            {summary ? (
              <>
                <span>Avg {fmtEnergy(summary.avg_energy_kwh_per_event * 1000)} Wh/event</span>
                <span>·</span>
                <span>{summary.total_events.toLocaleString()} events</span>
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
              <>
                <span>
                  Grid avg{" "}
                  {avgIntensity != null ? `${fmtNum(avgIntensity, 1)} g/kWh` : "—"}
                </span>
                {tier1Share != null && (
                  <span className={`badge ${tier1Share >= 50 ? "ok" : "warn"}`}>
                    {tier1Share}% measured (Tier 1)
                  </span>
                )}
              </>
            ) : (
              <span>{loading ? "Loading…" : "No data"}</span>
            )}
          </div>
        </div>

        <div className="kpi-cell">
          <div className="kpi-label">Total Inference Cost</div>
          <div className="kpi-value">
            {summary
              ? summary.total_cost_usd != null
                ? fmtCost(summary.total_cost_usd)
                : summary.total_tokens_processed != null
                ? summary.total_tokens_processed.toLocaleString()
                : "—"
              : "—"}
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
              <>
                <span>
                  {summary.total_tokens_processed != null
                    ? `${summary.total_tokens_processed.toLocaleString()} tokens`
                    : rangeLabel}
                </span>
                <span>·</span>
                <span>
                  {summary.unique_models} models · {summary.unique_providers} providers
                </span>
              </>
            ) : (
              <span>{loading ? "Loading…" : "No data"}</span>
            )}
          </div>
        </div>
      </section>

      {/* Main Chart Row: Carbon Trend + Model Footprint Ranking */}
      <section className="grid-charts">
        <div className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">Carbon Intensity Trend (gCO2e / kWh)</h2>
              <p className="card-subtitle">
                Chronological tracking from /analytics/carbon-trend ({rangeLabel})
              </p>
            </div>
          </div>

          <div className="card-legend">
            <span className="legend-item">
              <span className="legend-line" />
              Actual Carbon Intensity
            </span>
            {avgIntensity != null && (
              <span className="legend-item">
                <span className="legend-line dashed" />
                Average ({fmtNum(avgIntensity, 1)} gCO2e/kWh)
              </span>
            )}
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
                    ...(avgIntensity != null
                      ? [
                          {
                            label: "Average",
                            data: trend.map(() => avgIntensity),
                            borderColor: avgColor,
                            borderWidth: 1.2,
                            borderDash: [4, 4],
                            pointRadius: 0,
                            fill: false,
                          },
                        ]
                      : []),
                  ],
                }}
                options={{
                  responsive: true,
                  maintainAspectRatio: false,
                  interaction: { mode: "index", intersect: false },
                  plugins: {
                    legend: { display: false },
                    tooltip: {
                      backgroundColor: dark ? "#1d201b" : "#12331e",
                      titleColor: "#ffffff",
                      bodyColor: "#e8eee9",
                      padding: 10,
                      cornerRadius: 2,
                      callbacks: {
                        afterTitle: (items) => {
                          const idx = items[0]?.dataIndex;
                          const pt = idx != null ? trend[idx] : null;
                          return pt
                            ? `${pt.model_name}${pt.region ? ` · ${pt.region}` : ""}`
                            : "";
                        },
                      },
                    },
                  },
                  scales: {
                    y: {
                      beginAtZero: true,
                      grid: { color: gridColor },
                      border: { display: false },
                      ticks: {
                        color: tickColor,
                        font: { size: 11 },
                        callback: (v) => `${v} g`,
                      },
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
        </div>

        <div className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">Model Footprint Ranking</h2>
              <p className="card-subtitle">By cumulative carbon impact (/analytics/by-model)</p>
            </div>
          </div>

          {topModels.length > 0 ? (
            <div className="rank-list">
              {topModels.map((m, i) => (
                <div key={m.model_name}>
                  <div className="rank-item-head">
                    <span className="rank-item-name" title={m.model_name}>
                      {i + 1}. {m.model_name}
                    </span>
                    <span className="rank-item-val">
                      {fmtCarbon(m.total_carbon_gco2eq)} gCO2e
                    </span>
                  </div>
                  <div className="rank-bar-row">
                    <div className="rank-track">
                      <div
                        className="rank-fill"
                        style={{ width: `${Math.max(m.sharePct, 2)}%` }}
                      />
                    </div>
                    <span className="rank-pct">{Math.round(m.sharePct)}%</span>
                  </div>
                </div>
              ))}
            </div>
          ) : loading ? (
            <State title="Loading models…" />
          ) : (
            <State title="No model data" />
          )}
        </div>
      </section>

      {/* Bottom full-width card: Departments / Recent Events */}
      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">
              {tableTab === "departments"
                ? "Inference by Department & Team"
                : "Recent Logged Inference Events"}
            </h2>
            <p className="card-subtitle">
              {tableTab === "departments"
                ? "ESG attribution from /analytics/by-department"
                : "Latest raw events from /ingest/events"}
            </p>
          </div>
          <div>
            <button
              type="button"
              className={`tab-btn ${tableTab === "departments" ? "active" : ""}`}
              onClick={() => setTableTab("departments")}
            >
              Departments
            </button>
            <button
              type="button"
              className={`tab-btn ${tableTab === "events" ? "active" : ""}`}
              onClick={() => setTableTab("events")}
            >
              Recent Events
            </button>
          </div>
        </div>

        <div className="table-wrap">
          {tableTab === "departments" ? (
            depts && depts.length > 0 ? (
              <table>
                <thead>
                  <tr>
                    <th>Department / Team</th>
                    <th className="num">Events</th>
                    <th className="num">Energy (kWh)</th>
                    <th className="num">Carbon (gCO2e)</th>
                    <th className="num">Cost (USD)</th>
                    <th className="num">Avg Carbon / Event</th>
                    <th className="num">Carbon Share</th>
                  </tr>
                </thead>
                <tbody>
                  {depts.map((d) => (
                    <tr key={d.department}>
                      <td>{d.department}</td>
                      <td className="num">{d.event_count}</td>
                      <td className="num">{fmtEnergy(d.total_energy_kwh)} kWh</td>
                      <td className="num">{fmtCarbon(d.total_carbon_gco2eq)} gCO2e</td>
                      <td className="num">{fmtCost(d.total_cost_usd)}</td>
                      <td className="num">{fmtCarbon(d.avg_carbon_per_event_gco2eq)} gCO2e</td>
                      <td className="num">
                        {d.carbon_share_pct != null ? (
                          <span
                            className={
                              d.carbon_share_pct >= 40 ? "status-warn" : "status-ok"
                            }
                          >
                            {d.carbon_share_pct.toFixed(1)}%
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : loading ? (
              <State title="Loading departments…" />
            ) : (
              <State title="No department attribution data" />
            )
          ) : events && events.length > 0 ? (
            <table>
              <thead>
                <tr>
                  <th>Event</th>
                  <th>Model</th>
                  <th>Task Type</th>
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
    </>
  );
}
