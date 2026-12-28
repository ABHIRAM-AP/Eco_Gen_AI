import React, { useEffect, useState } from "react";
import { analytics, ingest } from "../api.js";
import { useTheme } from "../components/ThemeProvider.jsx";
import { fmtEnergy, fmtCarbon, fmtNum, fmtDateTime } from "../utils/format.js";
import { Bar } from "react-chartjs-2";
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  Tooltip,
  Legend,
} from "chart.js";

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip, Legend);

const numOrNull = (s) => {
  const v = String(s ?? "").trim();
  return v === "" ? null : Number(v);
};

const EMPTY_FORM = {
  model: "",
  gpu: "",
  numGpus: "",
  batch: "",
  pue: "",
  region: "",
  ci: "",
};

export default function Simulator() {
  const { dark } = useTheme();
  const [events, setEvents] = useState([]);
  const [baseId, setBaseId] = useState("");
  const [baseInfo, setBaseInfo] = useState(null);
  const [baseAnalytics, setBaseAnalytics] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [result, setResult] = useState(null);
  const [err, setErr] = useState(null);
  const [loadingEvents, setLoadingEvents] = useState(true);
  const [loadingBase, setLoadingBase] = useState(false);
  const [running, setRunning] = useState(false);

  const loadEvents = async () => {
    setLoadingEvents(true);
    setErr(null);
    try {
      const list = await ingest.events({ limit: 50 });
      setEvents(list);
      if (list.length > 0 && !baseId) {
        setBaseId(String(list[0].id));
      }
    } catch (e) {
      setErr(e.message);
    } finally {
      setLoadingEvents(false);
    }
  };

  useEffect(() => {
    loadEvents();
  }, []);

  useEffect(() => {
    if (!baseId) {
      setBaseInfo(null);
      setBaseAnalytics(null);
      return;
    }
    const found = events.find((e) => e.id === Number(baseId)) || null;
    setBaseInfo(found);
    setResult(null);
    setLoadingBase(true);
    analytics
      .event(Number(baseId))
      .then((a) => setBaseAnalytics(a))
      .catch(() => setBaseAnalytics(null))
      .finally(() => setLoadingBase(false));
  }, [baseId, events]);

  const setField = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const applyPreset = (patch) => {
    setForm((f) => ({ ...f, ...patch }));
  };

  const resetForm = () => {
    setForm(EMPTY_FORM);
    setResult(null);
  };

  async function runSimulation() {
    if (!baseId) return;
    setRunning(true);
    setErr(null);
    try {
      const body = {
        base_event_id: Number(baseId),
        alt_model_name: form.model.trim() || null,
        alt_gpu_model: form.gpu.trim() || null,
        alt_num_gpus: numOrNull(form.numGpus),
        alt_batch_size: numOrNull(form.batch),
        alt_pue: numOrNull(form.pue),
        alt_region: form.region.trim() || null,
        alt_carbon_intensity: numOrNull(form.ci),
      };
      const res = await analytics.simulate(body);
      setResult(res);
    } catch (e) {
      setErr(e.message);
    } finally {
      setRunning(false);
    }
  }

  const barCurrentColor = dark ? "#6c7267" : "#9c978b";
  const barAltColor = dark ? "#86c79a" : "#12331e";
  const gridColor = dark ? "#2b3028" : "#e3dfd5";
  const tickColor = dark ? "#939085" : "#6f6b61";

  const hasOverrides = Object.values(form).some((v) => String(v).trim() !== "");

  const energyReduced = result && result.energy_reduction_pct >= 0;
  const carbonReduced = result && result.carbon_reduction_pct >= 0;

  return (
    <>
      <div className="breadcrumb">
        EcoGen-AI / <strong>Simulator</strong>
      </div>

      <div className="page-header">
        <h1 className="page-title">What-If Impact Simulator</h1>
        <div className="header-actions">
          <button type="button" onClick={loadEvents} disabled={loadingEvents}>
            {loadingEvents ? "Loading…" : "Reload Events"}
          </button>
          <button type="button" onClick={resetForm} disabled={!hasOverrides && !result}>
            Reset Overrides
          </button>
          <button
            type="button"
            className="primary"
            onClick={runSimulation}
            disabled={running || !baseId}
          >
            {running ? "Running…" : "Run Simulation"}
          </button>
        </div>
      </div>

      {err && <div className="error-banner">API error: {err}</div>}

      {/* Toolbar: Select base event + quick override presets */}
      <div className="sim-toolbar">
        <div className="sim-toolbar-left">
          <label htmlFor="sim-base-event">Base Event</label>
          <select
            id="sim-base-event"
            className="ctrl"
            style={{ minWidth: "260px", maxWidth: "100%" }}
            value={baseId}
            onChange={(e) => setBaseId(e.target.value)}
            disabled={loadingEvents || events.length === 0}
          >
            <option value="">Select a logged event…</option>
            {events.map((e) => (
              <option key={e.id} value={e.id}>
                #{e.id} — {e.model_name} ({e.task_type || "task"})
                {e.region ? ` · ${e.region}` : ""}
              </option>
            ))}
          </select>
        </div>

        <div className="sim-presets" aria-label="Quick parameter presets">
          <span style={{ fontSize: "0.74rem", color: "var(--muted)", marginRight: "0.2rem" }}>
            Presets:
          </span>
          <button
            type="button"
            className="chip"
            onClick={() => applyPreset({ pue: "1.0" })}
          >
            PUE 1.0
          </button>
          <button
            type="button"
            className="chip"
            onClick={() =>
              applyPreset({
                batch: baseInfo?.batch_size ? String(baseInfo.batch_size * 2) : "2",
              })
            }
          >
            2× Batch Size
          </button>
          <button
            type="button"
            className="chip"
            onClick={() => applyPreset({ ci: "50" })}
          >
            Low-Carbon Grid (50)
          </button>
        </div>
      </div>

      {/* Side-by-side: Current vs Alternative */}
      <section className="sim-compare" aria-label="Current vs Alternative comparison">
        {/* LEFT COLUMN: CURRENT (BASELINE) */}
        <div className="sim-col current">
          <div className="sim-col-head">
            <div>
              <h2 className="card-title">Current Scenario</h2>
              <p className="card-subtitle">
                {baseInfo
                  ? `Event #${baseInfo.id} · Logged ${fmtDateTime(baseInfo.timestamp)}`
                  : "Baseline read-only parameters from /ingest/events"}
              </p>
            </div>
            <span className="badge neutral">Baseline</span>
          </div>

          <div className="sim-col-body">
            {baseInfo ? (
              <>
                <div className="sim-row">
                  <span className="sim-row-label">Model</span>
                  <span className="sim-row-val">{baseInfo.model_name}</span>
                </div>
                <div className="sim-row">
                  <span className="sim-row-label">Task Type</span>
                  <span className="sim-row-val">{baseInfo.task_type || "—"}</span>
                </div>
                <div className="sim-row">
                  <span className="sim-row-label">GPU Model</span>
                  <span className="sim-row-val">{baseInfo.gpu_model || "—"}</span>
                </div>
                <div className="sim-row">
                  <span className="sim-row-label">Number of GPUs</span>
                  <span className="sim-row-val">{baseInfo.num_gpus_used ?? "—"}</span>
                </div>
                <div className="sim-row">
                  <span className="sim-row-label">Batch Size</span>
                  <span className="sim-row-val">{baseInfo.batch_size ?? "—"}</span>
                </div>
                <div className="sim-row">
                  <span className="sim-row-label">Facility PUE</span>
                  <span className="sim-row-val">{baseInfo.pue ?? "—"}</span>
                </div>
                <div className="sim-row">
                  <span className="sim-row-label">Region</span>
                  <span className="sim-row-val">{baseInfo.region || "—"}</span>
                </div>
                <div className="sim-row">
                  <span className="sim-row-label">Carbon Intensity</span>
                  <span className="sim-row-val">
                    {baseInfo.carbon_intensity != null
                      ? `${fmtNum(baseInfo.carbon_intensity, 2)} gCO2e/kWh`
                      : "—"}
                  </span>
                </div>
                <div className="sim-row">
                  <span className="sim-row-label">Runtime / Power</span>
                  <span className="sim-row-val">
                    {fmtNum(baseInfo.runtime_sec, 3)} s ·{" "}
                    {baseInfo.power_draw_watts != null
                      ? `${fmtNum(baseInfo.power_draw_watts, 1)} W`
                      : "—"}
                  </span>
                </div>
              </>
            ) : (
              <div className="state">
                <div className="title">No event selected</div>
                Choose a base event above to inspect current parameters.
              </div>
            )}
          </div>

          <div className="sim-col-foot">
            <div className="sim-summary-inline">
              <div>
                <div className="mini-label">Current Energy</div>
                <div className="mini-val">
                  {result
                    ? `${fmtEnergy(result.original_energy_kwh)} kWh`
                    : baseAnalytics
                    ? `${fmtEnergy(baseAnalytics.energy.energy_kwh)} kWh`
                    : loadingBase
                    ? "…"
                    : "—"}
                </div>
              </div>
              <div>
                <div className="mini-label">Current Carbon</div>
                <div className="mini-val">
                  {result
                    ? `${fmtCarbon(result.original_carbon_gco2eq)} gCO2e`
                    : baseAnalytics
                    ? `${fmtCarbon(baseAnalytics.carbon.total_gco2eq)} gCO2e`
                    : loadingBase
                    ? "…"
                    : "—"}
                </div>
              </div>
            </div>
            {baseAnalytics && (
              <span className="badge neutral">
                {baseAnalytics.energy.computation_tier === "tier1_measured"
                  ? "Tier 1 Measured"
                  : "Tier 2 FLOPs"}
              </span>
            )}
          </div>
        </div>

        {/* RIGHT COLUMN: ALTERNATIVE (EDITABLE) */}
        <div className="sim-col alt">
          <div className="sim-col-head">
            <div>
              <h2 className="card-title">Alternative Scenario</h2>
              <p className="card-subtitle">
                Leave any field blank to keep the current event value
              </p>
            </div>
            <span className="badge ok">What-If</span>
          </div>

          <div className="sim-col-body">
            <div className="sim-row">
              <label className="sim-row-label" htmlFor="alt-model">
                Model
              </label>
              <input
                id="alt-model"
                className="ctrl"
                type="text"
                value={form.model}
                onChange={(e) => setField("model", e.target.value)}
                placeholder={baseInfo?.model_name || "Keep current model"}
              />
            </div>

            <div className="sim-row">
              <span className="sim-row-label">Task Type</span>
              <span className="sim-row-val" style={{ color: "var(--muted)" }}>
                {baseInfo?.task_type || "—"} (inherited)
              </span>
            </div>

            <div className="sim-row">
              <label className="sim-row-label" htmlFor="alt-gpu">
                GPU Model
              </label>
              <input
                id="alt-gpu"
                className="ctrl"
                type="text"
                value={form.gpu}
                onChange={(e) => setField("gpu", e.target.value)}
                placeholder={baseInfo?.gpu_model || "e.g. A100, H100, L4"}
              />
            </div>

            <div className="sim-row">
              <label className="sim-row-label" htmlFor="alt-num-gpus">
                Number of GPUs
              </label>
              <input
                id="alt-num-gpus"
                className="ctrl"
                type="number"
                min="1"
                value={form.numGpus}
                onChange={(e) => setField("numGpus", e.target.value)}
                placeholder={baseInfo?.num_gpus_used != null ? String(baseInfo.num_gpus_used) : "1"}
              />
            </div>

            <div className="sim-row">
              <label className="sim-row-label" htmlFor="alt-batch">
                Batch Size
              </label>
              <input
                id="alt-batch"
                className="ctrl"
                type="number"
                min="1"
                value={form.batch}
                onChange={(e) => setField("batch", e.target.value)}
                placeholder={baseInfo?.batch_size != null ? String(baseInfo.batch_size) : "1"}
              />
            </div>

            <div className="sim-row">
              <label className="sim-row-label" htmlFor="alt-pue">
                Facility PUE
              </label>
              <input
                id="alt-pue"
                className="ctrl"
                type="number"
                step="0.01"
                min="1.0"
                value={form.pue}
                onChange={(e) => setField("pue", e.target.value)}
                placeholder={baseInfo?.pue != null ? String(baseInfo.pue) : "e.g. 1.0"}
              />
            </div>

            <div className="sim-row">
              <label className="sim-row-label" htmlFor="alt-region">
                Region
              </label>
              <input
                id="alt-region"
                className="ctrl"
                type="text"
                value={form.region}
                onChange={(e) => setField("region", e.target.value)}
                placeholder={baseInfo?.region || "e.g. EU-NORTH"}
              />
            </div>

            <div className="sim-row">
              <label className="sim-row-label" htmlFor="alt-ci">
                Carbon Intensity
              </label>
              <input
                id="alt-ci"
                className="ctrl"
                type="number"
                step="0.1"
                min="0"
                value={form.ci}
                onChange={(e) => setField("ci", e.target.value)}
                placeholder={
                  baseInfo?.carbon_intensity != null
                    ? `${baseInfo.carbon_intensity} gCO2e/kWh`
                    : "gCO2e/kWh override"
                }
              />
            </div>

            <div className="sim-row">
              <span className="sim-row-label">Action</span>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <button
                  type="button"
                  className="primary"
                  onClick={runSimulation}
                  disabled={running || !baseId}
                >
                  {running ? "Running…" : "Compare Scenarios"}
                </button>
                <button type="button" onClick={resetForm} disabled={!hasOverrides && !result}>
                  Clear
                </button>
              </div>
            </div>
          </div>

          <div className="sim-col-foot">
            <div className="sim-summary-inline">
              <div>
                <div className="mini-label">Alternative Energy</div>
                <div className="mini-val">
                  {result ? `${fmtEnergy(result.simulated_energy_kwh)} kWh` : "Run to compute"}
                </div>
              </div>
              <div>
                <div className="mini-label">Alternative Carbon</div>
                <div className="mini-val">
                  {result ? `${fmtCarbon(result.simulated_carbon_gco2eq)} gCO2e` : "Run to compute"}
                </div>
              </div>
            </div>
            {result && (
              <span className={`badge ${carbonReduced ? "ok" : "warn"}`}>
                {carbonReduced
                  ? `${result.carbon_reduction_pct.toFixed(1)}% lower CO2e`
                  : `${Math.abs(result.carbon_reduction_pct).toFixed(1)}% higher CO2e`}
              </span>
            )}
          </div>
        </div>
      </section>

      {/* Simulation Results Section (strictly real POST /analytics/simulate output) */}
      {result && (
        <>
          <section className="kpi-strip" aria-label="Simulation impact deltas">
            <div className="kpi-cell">
              <div className="kpi-label">Energy Impact</div>
              <div className="kpi-value">
                {result.energy_delta_kwh > 0 ? "+" : ""}
                {fmtEnergy(result.energy_delta_kwh)}
                <span className="kpi-unit">kWh</span>
              </div>
              <div className="kpi-sub">
                <span className={`badge ${energyReduced ? "ok" : "warn"}`}>
                  {energyReduced ? "↓" : "↑"} {Math.abs(result.energy_reduction_pct).toFixed(2)}%{" "}
                  {energyReduced ? "reduction" : "increase"}
                </span>
              </div>
            </div>

            <div className="kpi-cell">
              <div className="kpi-label">Carbon Impact</div>
              <div className="kpi-value">
                {result.carbon_delta_gco2eq > 0 ? "+" : ""}
                {fmtCarbon(result.carbon_delta_gco2eq)}
                <span className="kpi-unit">gCO2e</span>
              </div>
              <div className="kpi-sub">
                <span className={`badge ${carbonReduced ? "ok" : "warn"}`}>
                  {carbonReduced ? "↓" : "↑"} {Math.abs(result.carbon_reduction_pct).toFixed(2)}%{" "}
                  {carbonReduced ? "reduction" : "increase"}
                </span>
              </div>
            </div>

            <div className="kpi-cell">
              <div className="kpi-label">Changes Applied</div>
              <div className="kpi-value">{result.changes_applied.length}</div>
              <div className="kpi-sub">Base Event #{result.base_event_id}</div>
            </div>
          </section>

          <section className="grid-2">
            <div className="card">
              <div className="card-head">
                <div>
                  <h2 className="card-title">Current vs Alternative Emissions</h2>
                  <p className="card-subtitle">Direct comparison (gCO2e) from /analytics/simulate</p>
                </div>
              </div>
              <div className="card-legend">
                <span className="legend-item">
                  <span className="legend-swatch" style={{ background: barCurrentColor }} />
                  Current (Original)
                </span>
                <span className="legend-item">
                  <span className="legend-swatch" style={{ background: barAltColor }} />
                  Alternative (Simulated)
                </span>
              </div>
              <div className="chart-box">
                <Bar
                  data={{
                    labels: ["Carbon Footprint (gCO2e)"],
                    datasets: [
                      {
                        label: "Current",
                        data: [result.original_carbon_gco2eq],
                        backgroundColor: barCurrentColor,
                        barPercentage: 0.55,
                      },
                      {
                        label: "Alternative",
                        data: [result.simulated_carbon_gco2eq],
                        backgroundColor: barAltColor,
                        barPercentage: 0.55,
                      },
                    ],
                  }}
                  options={{
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: {
                      y: {
                        beginAtZero: true,
                        grid: { color: gridColor },
                        border: { display: false },
                        ticks: { color: tickColor, font: { size: 11 } },
                      },
                      x: {
                        grid: { display: false },
                        ticks: { color: tickColor, font: { size: 12 } },
                      },
                    },
                  }}
                />
              </div>
            </div>

            <div className="card">
              <div className="card-head">
                <div>
                  <h2 className="card-title">Side-by-Side Results Table</h2>
                  <p className="card-subtitle">Exact delta breakdown returned by Layer 2</p>
                </div>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Metric</th>
                      <th className="num">Current</th>
                      <th className="num">Alternative</th>
                      <th className="num">Delta</th>
                      <th className="num">Reduction</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td>Energy (kWh)</td>
                      <td className="num">{fmtEnergy(result.original_energy_kwh)}</td>
                      <td className="num">{fmtEnergy(result.simulated_energy_kwh)}</td>
                      <td className="num">
                        {result.energy_delta_kwh > 0 ? "+" : ""}
                        {fmtEnergy(result.energy_delta_kwh)}
                      </td>
                      <td className="num">
                        <span className={energyReduced ? "status-ok" : "status-warn"}>
                          {result.energy_reduction_pct.toFixed(2)}%
                        </span>
                      </td>
                    </tr>
                    <tr>
                      <td>Carbon (gCO2e)</td>
                      <td className="num">{fmtCarbon(result.original_carbon_gco2eq)}</td>
                      <td className="num">{fmtCarbon(result.simulated_carbon_gco2eq)}</td>
                      <td className="num">
                        {result.carbon_delta_gco2eq > 0 ? "+" : ""}
                        {fmtCarbon(result.carbon_delta_gco2eq)}
                      </td>
                      <td className="num">
                        <span className={carbonReduced ? "status-ok" : "status-warn"}>
                          {result.carbon_reduction_pct.toFixed(2)}%
                        </span>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <div style={{ marginTop: "1rem" }}>
                <div className="kpi-label">Applied Changes</div>
                <ul className="changes-list">
                  {result.changes_applied.map((c, i) => (
                    <li key={i}>{c}</li>
                  ))}
                </ul>
              </div>
            </div>
          </section>
        </>
      )}
    </>
  );
}
