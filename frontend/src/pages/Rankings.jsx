import React, { useEffect, useMemo, useState } from "react";
import { analytics } from "../api.js";
import { fmtEnergy, fmtCarbon, fmtCost, fmtNum, downloadCsv } from "../utils/format.js";

const State = ({ title, children }) => (
  <div className="state">
    <div className="title">{title}</div>
    {children}
  </div>
);

export default function Rankings() {
  const [summary, setSummary] = useState(null);
  const [bench, setBench] = useState(null);
  const [models, setModels] = useState(null);
  const [providers, setProviders] = useState(null);
  const [depts, setDepts] = useState(null);
  const [tab, setTab] = useState("models");
  const [err, setErr] = useState(null);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    setErr(null);
    try {
      const [s, b, m, p, d] = await Promise.all([
        analytics.summary().catch(() => null),
        analytics.benchmarks().catch(() => []),
        analytics.byModel({ limit: 50 }).catch(() => []),
        analytics.byProvider().catch(() => []),
        analytics.byDepartment().catch(() => []),
      ]);
      setSummary(s);
      setBench(b);
      setModels(m);
      setProviders(p);
      setDepts(d);
    } catch (e) {
      setErr(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const modelBars = useMemo(() => {
    if (!models?.length) return [];
    const maxAvg = Math.max(...models.map((m) => m.avg_carbon_gco2eq || 0), 0);
    return models.slice(0, 6).map((m) => ({
      ...m,
      pct: maxAvg > 0 ? (m.avg_carbon_gco2eq / maxAvg) * 100 : 0,
    }));
  }, [models]);

  const providerBars = useMemo(() => {
    if (!providers?.length) return [];
    const total = providers.reduce((acc, p) => acc + (p.total_carbon_gco2eq || 0), 0);
    return [...providers]
      .sort((a, b) => b.total_carbon_gco2eq - a.total_carbon_gco2eq)
      .slice(0, 6)
      .map((p) => ({
        ...p,
        pct: total > 0 ? (p.total_carbon_gco2eq / total) * 100 : 0,
      }));
  }, [providers]);

  const exportActive = () => {
    if (tab === "models" && models?.length) {
      downloadCsv(
        "ecogen-model-rankings.csv",
        ["Model", "Provider", "Events", "Total Energy (kWh)", "Avg Energy (kWh)", "Total Carbon (gCO2e)", "Avg Carbon (gCO2e)", "Avg Tokens/kWh"],
        models.map((m) => [
          m.model_name,
          m.provider ?? "",
          m.event_count,
          m.total_energy_kwh,
          m.avg_energy_kwh,
          m.total_carbon_gco2eq,
          m.avg_carbon_gco2eq,
          m.avg_tokens_per_kwh ?? "",
        ])
      );
    } else if (tab === "benchmarks" && bench?.length) {
      downloadCsv(
        "ecogen-task-benchmarks.csv",
        ["Task Type", "Events", "Avg Energy (kWh)", "P50 Energy", "P95 Energy", "Total Energy", "Avg Carbon (gCO2e)", "Total Carbon (gCO2e)"],
        bench.map((b) => [
          b.task_type,
          b.event_count,
          b.avg_energy_kwh,
          b.p50_energy_kwh,
          b.p95_energy_kwh,
          b.total_energy_kwh,
          b.avg_carbon_gco2eq,
          b.total_carbon_gco2eq,
        ])
      );
    } else if (tab === "providers" && providers?.length) {
      downloadCsv(
        "ecogen-provider-comparison.csv",
        ["Provider", "Events", "Total Energy (kWh)", "Avg Energy (kWh)", "Total Carbon (gCO2e)", "Avg Carbon (gCO2e)", "Avg Tokens/kWh"],
        providers.map((p) => [
          p.provider,
          p.event_count,
          p.total_energy_kwh,
          p.avg_energy_kwh,
          p.total_carbon_gco2eq,
          p.avg_carbon_gco2eq,
          p.avg_tokens_per_kwh ?? "",
        ])
      );
    } else if (tab === "departments" && depts?.length) {
      downloadCsv(
        "ecogen-department-esg.csv",
        ["Department", "Events", "Total Energy (kWh)", "Total Carbon (gCO2e)", "Cost (USD)", "Avg Carbon/Event", "Carbon Share (%)"],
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
    }
  };

  return (
    <>
      <div className="breadcrumb">
        EcoGen-AI / <strong>Rankings</strong>
      </div>

      <div className="page-header">
        <h1 className="page-title">Efficiency Rankings & Benchmarks</h1>
        <div className="header-actions">
          <button type="button" onClick={load} disabled={loading}>
            {loading ? "Refreshing…" : "Refresh"}
          </button>
          <button type="button" onClick={exportActive}>
            Export CSV
          </button>
        </div>
      </div>

      {err && <div className="error-banner">API error: {err}</div>}

      <section className="kpi-strip cols-4">
        <div className="kpi-cell">
          <div className="kpi-label">Unique Models</div>
          <div className="kpi-value">{summary ? summary.unique_models : models?.length ?? "—"}</div>
          <div className="kpi-sub">Sorted by avg carbon/event</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">Providers</div>
          <div className="kpi-value">{summary ? summary.unique_providers : providers?.length ?? "—"}</div>
          <div className="kpi-sub">Cross-provider comparison</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">Task Types</div>
          <div className="kpi-value">{bench ? bench.length : "—"}</div>
          <div className="kpi-sub">Benchmarked workloads</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-label">Avg Carbon / Event</div>
          <div className="kpi-value">
            {summary ? fmtCarbon(summary.avg_carbon_gco2eq_per_event) : "—"}
            <span className="kpi-unit">gCO2e</span>
          </div>
          <div className="kpi-sub">Platform baseline</div>
        </div>
      </section>

      <section className="grid-2">
        <div className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">Model Efficiency (Avg gCO2e / Event)</h2>
              <p className="card-subtitle">Lower bar = more carbon efficient</p>
            </div>
          </div>
          {modelBars.length > 0 ? (
            <div className="rank-list">
              {modelBars.map((m, i) => (
                <div key={m.model_name}>
                  <div className="rank-item-head">
                    <span className="rank-item-name">
                      {i + 1}. {m.model_name}
                    </span>
                    <span className="rank-item-val">
                      {fmtCarbon(m.avg_carbon_gco2eq)} gCO2e
                    </span>
                  </div>
                  <div className="rank-bar-row">
                    <div className="rank-track">
                      <div className="rank-fill" style={{ width: `${Math.max(m.pct, 2)}%` }} />
                    </div>
                    <span className="rank-pct">{Math.round(m.pct)}%</span>
                  </div>
                </div>
              ))}
            </div>
          ) : loading ? (
            <State title="Loading…" />
          ) : (
            <State title="No model data" />
          )}
        </div>

        <div className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">Provider Carbon Share</h2>
              <p className="card-subtitle">Share of total operational + embodied emissions</p>
            </div>
          </div>
          {providerBars.length > 0 ? (
            <div className="rank-list">
              {providerBars.map((p, i) => (
                <div key={p.provider}>
                  <div className="rank-item-head">
                    <span className="rank-item-name">
                      {i + 1}. {p.provider}
                    </span>
                    <span className="rank-item-val">
                      {fmtCarbon(p.total_carbon_gco2eq)} gCO2e
                    </span>
                  </div>
                  <div className="rank-bar-row">
                    <div className="rank-track">
                      <div className="rank-fill" style={{ width: `${Math.max(p.pct, 2)}%` }} />
                    </div>
                    <span className="rank-pct">{Math.round(p.pct)}%</span>
                  </div>
                </div>
              ))}
            </div>
          ) : loading ? (
            <State title="Loading…" />
          ) : (
            <State title="No provider data" />
          )}
        </div>
      </section>

      <section className="card">
        <div className="card-head">
          <div>
            <h2 className="card-title">Detailed Breakdown Tables</h2>
            <p className="card-subtitle">All figures fetched directly from Layer 2 Analytics endpoints</p>
          </div>
          <div>
            {[
              { id: "models", label: "Models" },
              { id: "benchmarks", label: "Task Benchmarks" },
              { id: "providers", label: "Providers" },
              { id: "departments", label: "Departments" },
            ].map((t) => (
              <button
                key={t.id}
                type="button"
                className={`tab-btn ${tab === t.id ? "active" : ""}`}
                onClick={() => setTab(t.id)}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>

        <div className="table-wrap">
          {tab === "models" && (
            models?.length ? (
              <table>
                <thead>
                  <tr>
                    <th>Model</th>
                    <th>Provider</th>
                    <th className="num">Events</th>
                    <th className="num">Total Energy</th>
                    <th className="num">Avg Energy</th>
                    <th className="num">Total Carbon</th>
                    <th className="num">Avg Carbon</th>
                    <th className="num">Avg Tokens/kWh</th>
                  </tr>
                </thead>
                <tbody>
                  {models.map((m) => (
                    <tr key={m.model_name}>
                      <td>{m.model_name}</td>
                      <td>{m.provider || "—"}</td>
                      <td className="num">{m.event_count}</td>
                      <td className="num">{fmtEnergy(m.total_energy_kwh)} kWh</td>
                      <td className="num">{fmtEnergy(m.avg_energy_kwh)} kWh</td>
                      <td className="num">{fmtCarbon(m.total_carbon_gco2eq)} gCO2e</td>
                      <td className="num">{fmtCarbon(m.avg_carbon_gco2eq)} gCO2e</td>
                      <td className="num">{m.avg_tokens_per_kwh != null ? fmtNum(m.avg_tokens_per_kwh, 0) : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <State title={loading ? "Loading…" : "No model data"} />
            )
          )}

          {tab === "benchmarks" && (
            bench?.length ? (
              <table>
                <thead>
                  <tr>
                    <th>Task Type</th>
                    <th className="num">Events</th>
                    <th className="num">Avg Energy</th>
                    <th className="num">Min</th>
                    <th className="num">P50</th>
                    <th className="num">P95</th>
                    <th className="num">Max</th>
                    <th className="num">Avg Carbon</th>
                    <th className="num">Total Carbon</th>
                  </tr>
                </thead>
                <tbody>
                  {bench.map((b) => (
                    <tr key={b.task_type}>
                      <td>{b.task_type}</td>
                      <td className="num">{b.event_count}</td>
                      <td className="num">{fmtEnergy(b.avg_energy_kwh)} kWh</td>
                      <td className="num">{fmtEnergy(b.min_energy_kwh)}</td>
                      <td className="num">{fmtEnergy(b.p50_energy_kwh)}</td>
                      <td className="num">{fmtEnergy(b.p95_energy_kwh)}</td>
                      <td className="num">{fmtEnergy(b.max_energy_kwh)}</td>
                      <td className="num">{fmtCarbon(b.avg_carbon_gco2eq)} gCO2e</td>
                      <td className="num">{fmtCarbon(b.total_carbon_gco2eq)} gCO2e</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <State title={loading ? "Loading…" : "No benchmark data"} />
            )
          )}

          {tab === "providers" && (
            providers?.length ? (
              <table>
                <thead>
                  <tr>
                    <th>Provider</th>
                    <th className="num">Events</th>
                    <th className="num">Total Energy</th>
                    <th className="num">Avg Energy</th>
                    <th className="num">Total Carbon</th>
                    <th className="num">Avg Carbon</th>
                    <th className="num">Avg Tokens/kWh</th>
                  </tr>
                </thead>
                <tbody>
                  {providers.map((p) => (
                    <tr key={p.provider}>
                      <td>{p.provider}</td>
                      <td className="num">{p.event_count}</td>
                      <td className="num">{fmtEnergy(p.total_energy_kwh)} kWh</td>
                      <td className="num">{fmtEnergy(p.avg_energy_kwh)} kWh</td>
                      <td className="num">{fmtCarbon(p.total_carbon_gco2eq)} gCO2e</td>
                      <td className="num">{fmtCarbon(p.avg_carbon_gco2eq)} gCO2e</td>
                      <td className="num">{p.avg_tokens_per_kwh != null ? fmtNum(p.avg_tokens_per_kwh, 0) : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <State title={loading ? "Loading…" : "No provider data"} />
            )
          )}

          {tab === "departments" && (
            depts?.length ? (
              <table>
                <thead>
                  <tr>
                    <th>Department</th>
                    <th className="num">Events</th>
                    <th className="num">Total Energy</th>
                    <th className="num">Total Carbon</th>
                    <th className="num">Total Cost</th>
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
                        {d.carbon_share_pct != null ? `${d.carbon_share_pct.toFixed(1)}%` : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <State title={loading ? "Loading…" : "No department data"} />
            )
          )}
        </div>
      </section>
    </>
  );
}
