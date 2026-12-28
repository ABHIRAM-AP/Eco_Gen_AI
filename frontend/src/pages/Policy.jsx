import React, { useEffect, useState } from "react";
import { analytics } from "../api.js";
import { fmtEnergy, fmtCarbon, fmtCost, fmtDate } from "../utils/format.js";

const State = ({ title, children }) => (
  <div className="state">
    <div className="title">{title}</div>
    {children}
  </div>
);

export default function Policy() {
  const [profile, setProfile] = useState("default");
  const [policy, setPolicy] = useState(null);
  const [summary, setSummary] = useState(null);
  const [err, setErr] = useState(null);
  const [loading, setLoading] = useState(true);

  const load = async (targetProfile = profile) => {
    setLoading(true);
    setErr(null);
    setPolicy(null);
    setSummary(null);
    try {
      const p = await analytics.policy({ profile: targetProfile });
      setPolicy(p);
      try {
        setSummary(await analytics.summary({ profile: targetProfile }));
      } catch {
        setSummary(null);
      }
    } catch (e) {
      setErr(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load(profile);
  }, []);

  const enabledOutputs = policy
    ? Object.entries(policy.outputs || {})
        .filter(([, v]) => v)
        .map(([k]) => k)
    : [];

  const disabledOutputs = policy
    ? Object.entries(policy.outputs || {})
        .filter(([, v]) => !v)
        .map(([k]) => k)
    : [];

  const budgets = policy
    ? Object.entries(policy.department_carbon_budget_gco2eq || {})
    : [];

  return (
    <>
      <div className="breadcrumb">
        EcoGen-AI / <strong>Policy</strong>
      </div>

      <div className="page-header">
        <h1 className="page-title">Governance & Policy Profiles</h1>
        <div className="header-actions">
          <select
            className="ctrl"
            aria-label="Policy profile"
            value={profile}
            onChange={(e) => {
              const next = e.target.value;
              setProfile(next);
              load(next);
            }}
          >
            <option value="default">default</option>
            <option value="strict_example">strict_example</option>
          </select>
          <button type="button" className="primary" onClick={() => load(profile)} disabled={loading}>
            {loading ? "Loading…" : "Reload Profile"}
          </button>
        </div>
      </div>

      {err && <div className="error-banner">API error: {err}</div>}

      {/* Joined 3-column KPI strip showing real effect of active policy */}
      <section className="kpi-strip">
        <div className="kpi-cell">
          <div className="kpi-label">Visible Events</div>
          <div className="kpi-value">
            {summary ? summary.total_events.toLocaleString() : "—"}
          </div>
          <div className="kpi-sub">
            {summary
              ? `${summary.unique_models} models · ${summary.unique_departments} depts`
              : loading
              ? "Loading…"
              : "Summary restricted or empty"}
          </div>
        </div>

        <div className="kpi-cell">
          <div className="kpi-label">Filtered Energy</div>
          <div className="kpi-value">
            {summary ? fmtEnergy(summary.total_energy_kwh) : "—"}
            <span className="kpi-unit">kWh</span>
          </div>
          <div className="kpi-sub">
            {summary
              ? `Avg ${fmtEnergy(summary.avg_energy_kwh_per_event * 1000)} Wh/event`
              : `Active profile: ${profile}`}
          </div>
        </div>

        <div className="kpi-cell">
          <div className="kpi-label">Filtered Carbon</div>
          <div className="kpi-value">
            {summary ? fmtCarbon(summary.total_carbon_gco2eq) : "—"}
            <span className="kpi-unit">gCO2e</span>
          </div>
          <div className="kpi-sub">
            {summary ? (
              <span>
                Avg {fmtCarbon(summary.avg_carbon_gco2eq_per_event)} gCO2e/event
              </span>
            ) : (
              <span>Scoped by policy row filters</span>
            )}
          </div>
        </div>
      </section>

      <section className="grid-2">
        {/* Left: Profile Rules */}
        <div className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">Active Profile Rules</h2>
              <p className="card-subtitle">
                Resolved from X-Company-ID, ?company_id, ?profile, or default
              </p>
            </div>
            {policy && <span className="badge ok">{policy.name}</span>}
          </div>

          {policy ? (
            <div>
              <div className="kv-row">
                <span className="kv-key">Profile Name</span>
                <span className="kv-val">
                  <strong>{policy.name}</strong>
                </span>
              </div>

              <div className="kv-row">
                <span className="kv-key">Row Filters</span>
                <span className="kv-val">
                  {Object.keys(policy.row_filters || {}).length > 0 ? (
                    <code className="inline">{JSON.stringify(policy.row_filters)}</code>
                  ) : (
                    <span style={{ color: "var(--muted)" }}>None (all events visible)</span>
                  )}
                </span>
              </div>

              <div className="kv-row">
                <span className="kv-key">Masked Fields</span>
                <span className="kv-val">
                  {policy.mask_fields?.length ? (
                    policy.mask_fields.map((f) => (
                      <span key={f} className="badge warn">
                        {f}
                      </span>
                    ))
                  ) : (
                    <span style={{ color: "var(--muted)" }}>None</span>
                  )}
                </span>
              </div>

              <div className="kv-row">
                <span className="kv-key">Allowed Outputs</span>
                <span className="kv-val">
                  {enabledOutputs.length > 0 ? (
                    enabledOutputs.map((k) => (
                      <span key={k} className="badge ok">
                        {k}
                      </span>
                    ))
                  ) : (
                    <span style={{ color: "var(--muted)" }}>None</span>
                  )}
                </span>
              </div>

              {disabledOutputs.length > 0 && (
                <div className="kv-row">
                  <span className="kv-key">Restricted Outputs</span>
                  <span className="kv-val">
                    {disabledOutputs.map((k) => (
                      <span key={k} className="badge neutral">
                        {k}
                      </span>
                    ))}
                  </span>
                </div>
              )}

              <div className="kv-row">
                <span className="kv-key">Feature Flags</span>
                <span className="kv-val">
                  {Object.entries(policy.flags || {}).map(([k, v]) => (
                    <span key={k} className={`badge ${v ? "ok" : "neutral"}`}>
                      {k}: {String(v)}
                    </span>
                  ))}
                </span>
              </div>

              <div className="kv-row">
                <span className="kv-key">Calculation Methods</span>
                <span className="kv-val">
                  {Object.entries(policy.methods || {}).map(([k, v]) => (
                    <code key={k} className="inline">
                      {k}: {String(v)}
                    </code>
                  ))}
                </span>
              </div>
            </div>
          ) : loading ? (
            <State title="Loading policy…" />
          ) : (
            <State title="No policy loaded" />
          )}
        </div>

        {/* Right: Budgets & Filtered Numbers */}
        <div className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">Impact & Department Budgets</h2>
              <p className="card-subtitle">Real analytics output under the selected policy</p>
            </div>
          </div>

          {summary ? (
            <div className="table-wrap" style={{ marginBottom: "1.25rem" }}>
              <table>
                <tbody>
                  <tr>
                    <td>Date Range</td>
                    <td className="num">
                      {fmtDate(summary.date_range_start)} – {fmtDate(summary.date_range_end)}
                    </td>
                  </tr>
                  <tr>
                    <td>Total Cost</td>
                    <td className="num">{fmtCost(summary.total_cost_usd)}</td>
                  </tr>
                  <tr>
                    <td>Tier 1 (Measured)</td>
                    <td className="num">{summary.tier1_event_count} events</td>
                  </tr>
                  <tr>
                    <td>Tier 2 (FLOPs Est.)</td>
                    <td className="num">{summary.tier2_event_count} events</td>
                  </tr>
                  <tr>
                    <td>Unique Providers</td>
                    <td className="num">{summary.unique_providers}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          ) : !loading && policy ? (
            <div className="info-banner">
              Summary endpoint is restricted or has no visible events under the{" "}
              <strong>{policy.name}</strong> profile.
            </div>
          ) : null}

          <div className="kpi-label" style={{ marginBottom: "0.5rem" }}>
            Department Carbon Budgets (gCO2e)
          </div>
          {budgets.length > 0 ? (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Department</th>
                    <th className="num">Budget Cap</th>
                  </tr>
                </thead>
                <tbody>
                  {budgets.map(([dept, cap]) => (
                    <tr key={dept}>
                      <td>{dept}</td>
                      <td className="num">{Number(cap).toLocaleString()} gCO2e</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p style={{ fontSize: "0.82rem", color: "var(--muted)" }}>
              No department carbon budgets configured in this profile.
            </p>
          )}
        </div>
      </section>
    </>
  );
}
