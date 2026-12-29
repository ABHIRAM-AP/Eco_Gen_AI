import React, { useEffect, useState } from "react";
import { optimize } from "../api.js";
import { useTheme } from "../components/ThemeProvider.jsx";
import { fmtNum, fmtDateTime } from "../utils/format.js";
import { Line } from "react-chartjs-2";
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Tooltip,
} from "chart.js";

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Tooltip);

const State = ({ title, children }) => (
  <div className="state">
    <div className="title">{title}</div>
    {children}
  </div>
);

export default function Optimization() {
  const { dark } = useTheme();
  const [health, setHealth] = useState(null);
  const [status, setStatus] = useState("checking"); // checking | online | unavailable
  const [region, setRegion] = useState("US-West");
  const [hours, setHours] = useState(24);
  const [forecastData, setForecastData] = useState(null);
  const [greenest, setGreenest] = useState(null);
  const [currentCarbon, setCurrentCarbon] = useState(null);
  const [forecastErr, setForecastErr] = useState(null);
  const [loadingForecast, setLoadingForecast] = useState(false);

  const [predForm, setPredForm] = useState({
    model_name: "",
    task_type: "text-generation",
    tokens_in: "512",
    pue: "1.2",
    num_gpus_used: "1",
    batch_size: "1",
    gpu_model: "",
    region: "",
  });
  const [predResult, setPredResult] = useState(null);
  const [predErr, setPredErr] = useState(null);
  const [predicting, setPredicting] = useState(false);

  const [routeForm, setRouteForm] = useState({
    task_type: "chat",
    tokens_in: "512",
    urgent: false,
    deadline_hours: "6",
    max_latency_sec: "",
    region: "",
    model_name: "",
    policy_name: "default",
  });
  const [routeResult, setRouteResult] = useState(null);
  const [routeErr, setRouteErr] = useState(null);
  const [routing, setRouting] = useState(false);

  const checkHealth = async () => {
    setStatus("checking");
    try {
      const h = await optimize.health();
      setHealth(h);
      setStatus("online");
    } catch {
      setHealth(null);
      setStatus("unavailable");
    }
  };

  useEffect(() => {
    checkHealth();
  }, []);

  const loadForecast = async () => {
    if (status !== "online" || !region.trim()) return;
    setLoadingForecast(true);
    setForecastErr(null);
    try {
      const [fc, gh, cur] = await Promise.all([
        optimize.forecast(region.trim(), hours),
        optimize.greenestHour(region.trim(), hours).catch(() => null),
        optimize.currentCarbon(region.trim()).catch(() => null),
      ]);
      setForecastData(fc);
      setGreenest(gh);
      setCurrentCarbon(cur);
    } catch (e) {
      setForecastErr(e.message);
      setForecastData(null);
    } finally {
      setLoadingForecast(false);
    }
  };

  useEffect(() => {
    if (status === "online") {
      loadForecast();
    }
  }, [status]);

  const runPredict = async (e) => {
    e.preventDefault();
    if (!predForm.model_name.trim()) return;
    setPredicting(true);
    setPredErr(null);
    try {
      const res = await optimize.predict({
        model_name: predForm.model_name.trim(),
        task_type: predForm.task_type.trim() || "text-generation",
        tokens_in: Number(predForm.tokens_in) || 0,
        pue: Number(predForm.pue) || 1.2,
        num_gpus_used: Number(predForm.num_gpus_used) || 1,
        batch_size: Number(predForm.batch_size) || 1,
        gpu_model: predForm.gpu_model.trim() || null,
        region: predForm.region.trim() || null,
      });
      setPredResult(res);
    } catch (err) {
      setPredErr(err.message);
      setPredResult(null);
    } finally {
      setPredicting(false);
    }
  };

  const runRoute = async (e) => {
    e.preventDefault();
    setRouting(true);
    setRouteErr(null);
    try {
      const body = {
        task_type: routeForm.task_type.trim() || "chat",
        tokens_in: Number(routeForm.tokens_in) || 0,
        urgent: !!routeForm.urgent,
        policy_name: routeForm.policy_name.trim() || "default",
      };
      if (routeForm.deadline_hours.trim())
        body.deadline_hours = Number(routeForm.deadline_hours);
      if (routeForm.max_latency_sec.trim())
        body.max_latency_sec = Number(routeForm.max_latency_sec);
      if (routeForm.region.trim()) body.region = routeForm.region.trim();
      if (routeForm.model_name.trim()) body.model_name = routeForm.model_name.trim();
      const res = await optimize.route(body);
      setRouteResult(res);
    } catch (err) {
      setRouteErr(err.message);
      setRouteResult(null);
    } finally {
      setRouting(false);
    }
  };

  const lineColor = dark ? "#86c79a" : "#12331e";
  const gridColor = dark ? "#2b3028" : "#e3dfd5";
  const tickColor = dark ? "#939085" : "#6f6b61";

  return (
    <>
      <div className="breadcrumb">
        EcoGen-AI / <strong>Optimization</strong>
      </div>

      <div className="page-header">
        <h1 className="page-title">Carbon Forecast & Optimization</h1>
        <div className="header-actions">
          <span
            className={`badge ${
              status === "online" ? "ok" : status === "checking" ? "neutral" : "warn"
            }`}
          >
            {status === "online"
              ? "Layer 3 Connected"
              : status === "checking"
              ? "Checking /optimize…"
              : "Layer 3 Not Mounted"}
          </span>
          <button type="button" onClick={checkHealth}>
            Retry Connection
          </button>
        </div>
      </div>

      {status === "unavailable" && (
        <>
          <div className="info-banner">
            <strong>Layer 3 Optimization API (/optimize) is not mounted on this server yet.</strong>{" "}
            Per repository configuration, <code className="inline">src/optimization_layer/api.py</code>{" "}
            runs standalone (port 8003) and is not yet mounted in <code className="inline">main.py</code>.
            No placeholder metrics are shown.
          </div>

          <section className="card">
            <div className="card-head">
              <div>
                <h2 className="card-title">Available Layer 3 Endpoints</h2>
                <p className="card-subtitle">
                  These views activate automatically when /optimize is reachable
                </p>
              </div>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Endpoint</th>
                    <th>Method</th>
                    <th>Purpose</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td><code className="inline">/optimize/health</code></td>
                    <td>GET</td>
                    <td>Health check & capability summary for Layer 3</td>
                  </tr>
                  <tr>
                    <td><code className="inline">/optimize/forecast/&#123;region&#125;</code></td>
                    <td>GET</td>
                    <td>24-hour predicted grid carbon intensity (gCO2e/kWh)</td>
                  </tr>
                  <tr>
                    <td><code className="inline">/optimize/greenest-hour/&#123;region&#125;</code></td>
                    <td>GET</td>
                    <td>Lowest-carbon scheduling window in the forecast horizon</td>
                  </tr>
                  <tr>
                    <td><code className="inline">/optimize/current-carbon/&#123;region&#125;</code></td>
                    <td>GET</td>
                    <td>Latest available regional carbon intensity reading</td>
                  </tr>
                  <tr>
                    <td><code className="inline">/optimize/predict</code></td>
                    <td>POST</td>
                    <td>Predicted latency (sec) and energy (Wh) for a candidate run</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}

      {status === "online" && (
        <>
          <section className="kpi-strip">
            <div className="kpi-cell">
              <div className="kpi-label">Current Carbon Intensity</div>
              <div className="kpi-value">
                {currentCarbon
                  ? fmtNum(currentCarbon.carbon_intensity_gco2_per_kwh, 1)
                  : "—"}
                <span className="kpi-unit">g/kWh</span>
              </div>
              <div className="kpi-sub">{currentCarbon?.region || region}</div>
            </div>

            <div className="kpi-cell">
              <div className="kpi-label">Greenest Forecast Window</div>
              <div className="kpi-value">
                {greenest
                  ? fmtNum(greenest.predicted_carbon_intensity_gco2_per_kwh, 1)
                  : "—"}
                <span className="kpi-unit">g/kWh</span>
              </div>
              <div className="kpi-sub">
                {greenest ? fmtDateTime(greenest.timestamp) : "—"}
              </div>
            </div>

            <div className="kpi-cell">
              <div className="kpi-label">Service Status</div>
              <div className="kpi-value" style={{ fontSize: "1.45rem" }}>
                {health?.status || "operational"}
              </div>
              <div className="kpi-sub">{health?.service || "Layer 3 Optimization"}</div>
            </div>
          </section>

          <section className="card">
            <div className="card-head">
              <div>
                <h2 className="card-title">Regional Carbon Forecast</h2>
                <p className="card-subtitle">
                  Hourly predicted gCO2e/kWh from /optimize/forecast/{region}
                </p>
              </div>
              <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                <select
                  className="ctrl"
                  aria-label="Forecast region"
                  style={{ width: "130px" }}
                  value={region}
                  onChange={(e) => setRegion(e.target.value)}
                >
                  <option value="US-West">US-West</option>
                  <option value="UK">UK</option>
                  <option value="Germany">Germany</option>
                  <option value="India">India</option>
                  <option value="Norway">Norway</option>
                </select>
                <select
                  className="ctrl"
                  value={hours}
                  onChange={(e) => setHours(Number(e.target.value))}
                >
                  <option value={12}>12 hours</option>
                  <option value={24}>24 hours</option>
                  <option value={48}>48 hours</option>
                </select>
                <button
                  type="button"
                  className="primary"
                  onClick={loadForecast}
                  disabled={loadingForecast}
                >
                  {loadingForecast ? "Loading…" : "Load Forecast"}
                </button>
              </div>
            </div>

            {forecastErr && <div className="error-banner">{forecastErr}</div>}

            <div className="chart-box tall">
              {forecastData?.forecast?.length ? (
                <Line
                  data={{
                    labels: forecastData.forecast.map((p) => fmtDateTime(p.timestamp)),
                    datasets: [
                      {
                        label: "Forecast gCO2e/kWh",
                        data: forecastData.forecast.map(
                          (p) => p.predicted_carbon_intensity_gco2_per_kwh
                        ),
                        borderColor: lineColor,
                        borderWidth: 1.8,
                        borderDash: [5, 4],
                        pointRadius: 2,
                        fill: false,
                        tension: 0.25,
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
                        ticks: { color: tickColor, font: { size: 11 }, maxTicksLimit: 8 },
                      },
                    },
                  }}
                />
              ) : (
                <State title={loadingForecast ? "Loading forecast…" : "No forecast data"} />
              )}
            </div>
          </section>

          <section className="card">
            <div className="card-head">
              <div>
                <h2 className="card-title">Latency & Energy Predictor</h2>
                <p className="card-subtitle">
                  Estimate hypothetical inference impact via POST /optimize/predict
                </p>
              </div>
            </div>

            <form onSubmit={runPredict}>
              <div className="form-grid">
                <div className="field">
                  <label htmlFor="p-model">Model Name</label>
                  <input
                    id="p-model"
                    value={predForm.model_name}
                    onChange={(e) => setPredForm((f) => ({ ...f, model_name: e.target.value }))}
                    placeholder="e.g. gemini-2.0-flash"
                    required
                  />
                </div>
                <div className="field">
                  <label htmlFor="p-task">Task Type</label>
                  <input
                    id="p-task"
                    value={predForm.task_type}
                    onChange={(e) => setPredForm((f) => ({ ...f, task_type: e.target.value }))}
                  />
                </div>
                <div className="field">
                  <label htmlFor="p-tokens">Input Tokens</label>
                  <input
                    id="p-tokens"
                    type="number"
                    min="0"
                    value={predForm.tokens_in}
                    onChange={(e) => setPredForm((f) => ({ ...f, tokens_in: e.target.value }))}
                  />
                </div>
                <div className="field">
                  <label htmlFor="p-pue">PUE</label>
                  <input
                    id="p-pue"
                    type="number"
                    step="0.01"
                    min="1.0"
                    value={predForm.pue}
                    onChange={(e) => setPredForm((f) => ({ ...f, pue: e.target.value }))}
                  />
                </div>
                <div className="field">
                  <label htmlFor="p-gpu">GPU Model</label>
                  <input
                    id="p-gpu"
                    value={predForm.gpu_model}
                    onChange={(e) => setPredForm((f) => ({ ...f, gpu_model: e.target.value }))}
                    placeholder="Optional"
                  />
                </div>
                <div className="field">
                  <label htmlFor="p-region">Region</label>
                  <input
                    id="p-region"
                    value={predForm.region}
                    onChange={(e) => setPredForm((f) => ({ ...f, region: e.target.value }))}
                    placeholder="Optional"
                  />
                </div>
              </div>
              <button type="submit" className="primary" disabled={predicting}>
                {predicting ? "Predicting…" : "Predict Impact"}
              </button>
            </form>

            {predErr && (
              <div className="error-banner" style={{ marginTop: "1rem", marginBottom: 0 }}>
                {predErr}
              </div>
            )}

            {predResult && (
              <div className="kpi-strip" style={{ marginTop: "1rem", marginBottom: 0 }}>
                <div className="kpi-cell">
                  <div className="kpi-label">Predicted Latency</div>
                  <div className="kpi-value">
                    {fmtNum(predResult.latency_sec, 4)}
                    <span className="kpi-unit">sec</span>
                  </div>
                </div>
                <div className="kpi-cell">
                  <div className="kpi-label">Predicted Energy</div>
                  <div className="kpi-value">
                    {fmtNum(predResult.energy_Wh, 4)}
                    <span className="kpi-unit">Wh</span>
                  </div>
                </div>
                <div className="kpi-cell">
                  <div className="kpi-label">Model Family</div>
                  <div className="kpi-value" style={{ fontSize: "1.35rem" }}>
                    {predResult.model_family}
                  </div>
                </div>
              </div>
            )}
          </section>

          <section className="card">
            <div className="card-head">
              <div>
                <h2 className="card-title">Route Optimizer</h2>
                <p className="card-subtitle">
                  Recommend (model, region, time) via POST /optimize/route
                </p>
              </div>
            </div>

            <form onSubmit={runRoute}>
              <div className="form-grid">
                <div className="field">
                  <label htmlFor="r-task">Task Type</label>
                  <input
                    id="r-task"
                    value={routeForm.task_type}
                    onChange={(e) => setRouteForm((f) => ({ ...f, task_type: e.target.value }))}
                  />
                </div>
                <div className="field">
                  <label htmlFor="r-tokens">Input Tokens</label>
                  <input
                    id="r-tokens"
                    type="number"
                    min="0"
                    value={routeForm.tokens_in}
                    onChange={(e) => setRouteForm((f) => ({ ...f, tokens_in: e.target.value }))}
                  />
                </div>
                <div className="field">
                  <label htmlFor="r-deadline">Deadline (hours)</label>
                  <input
                    id="r-deadline"
                    type="number"
                    min="1"
                    value={routeForm.deadline_hours}
                    onChange={(e) => setRouteForm((f) => ({ ...f, deadline_hours: e.target.value }))}
                  />
                </div>
                <div className="field">
                  <label htmlFor="r-maxlat">Max Latency (sec)</label>
                  <input
                    id="r-maxlat"
                    type="number"
                    step="0.1"
                    min="0"
                    value={routeForm.max_latency_sec}
                    onChange={(e) => setRouteForm((f) => ({ ...f, max_latency_sec: e.target.value }))}
                    placeholder="Optional"
                  />
                </div>
                <div className="field">
                  <label htmlFor="r-region">Preferred Region</label>
                  <input
                    id="r-region"
                    value={routeForm.region}
                    onChange={(e) => setRouteForm((f) => ({ ...f, region: e.target.value }))}
                    placeholder="Optional"
                  />
                </div>
                <div className="field">
                  <label htmlFor="r-model">Preferred Model</label>
                  <input
                    id="r-model"
                    value={routeForm.model_name}
                    onChange={(e) => setRouteForm((f) => ({ ...f, model_name: e.target.value }))}
                    placeholder="Optional"
                  />
                </div>
              </div>
              <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" }}>
                <label style={{ display: "flex", alignItems: "center", gap: "0.35rem" }}>
                  <input
                    type="checkbox"
                    checked={routeForm.urgent}
                    onChange={(e) => setRouteForm((f) => ({ ...f, urgent: e.target.checked }))}
                  />
                  Urgent (first forecast hour)
                </label>
                <button type="submit" className="primary" disabled={routing}>
                  {routing ? "Routing…" : "Recommend Route"}
                </button>
              </div>
            </form>

            {routeErr && (
              <div className="error-banner" style={{ marginTop: "1rem", marginBottom: 0 }}>
                {routeErr}
              </div>
            )}

            {routeResult && (
              <div className="kpi-strip" style={{ marginTop: "1rem", marginBottom: 0 }}>
                <div className="kpi-cell">
                  <div className="kpi-label">Recommended Model</div>
                  <div className="kpi-value" style={{ fontSize: "1.1rem" }}>{routeResult.model}</div>
                  <div className="kpi-sub">{routeResult.region}</div>
                </div>
                <div className="kpi-cell">
                  <div className="kpi-label">Scheduled Time</div>
                  <div className="kpi-value" style={{ fontSize: "1.1rem" }}>{fmtDateTime(routeResult.time)}</div>
                  <div className="kpi-sub">{routeResult.latency_sec} sec latency</div>
                </div>
                <div className="kpi-cell">
                  <div className="kpi-label">Energy / CO₂</div>
                  <div className="kpi-value">
                    {fmtNum(routeResult.energy_Wh, 4)} <span className="kpi-unit">Wh</span>
                  </div>
                  <div className="kpi-sub">{fmtNum(routeResult.co2_g, 4)} g CO₂</div>
                </div>
                <div className="kpi-cell">
                  <div className="kpi-label">Saving vs Default</div>
                  <div className="kpi-value">
                    {fmtNum(routeResult.saving_vs_default_g, 4)} <span className="kpi-unit">g</span>
                  </div>
                  <div className="kpi-sub">{routeResult.reason}</div>
                </div>
              </div>
            )}
          </section>
        </>
      )}
    </>
  );
}
