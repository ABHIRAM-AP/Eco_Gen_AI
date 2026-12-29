const BASE = "";

function qs(query) {
  if (!query) return "";
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(query)) {
    if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  }
  const s = p.toString();
  return s ? "?" + s : "";
}

async function j(path, { method = "GET", body, query } = {}) {
  const res = await fetch(BASE + path + qs(query), {
    method,
    headers: body
      ? { "Content-Type": "application/json", "Accept": "application/json" }
      : { "Accept": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const e = await res.json();
      detail = e.detail || detail;
    } catch {}
    throw new Error(`${res.status} ${detail}`);
  }
  return res.json();
}

export const analytics = {
  health: () => j("/analytics/"),
  policy: (q = {}) => j("/analytics/policy", { query: q }),
  summary: (q = {}) => j("/analytics/summary", { query: q }),
  event: (id, q = {}) => j(`/analytics/event/${id}`, { query: q }),
  benchmarks: (q = {}) => j("/analytics/benchmarks", { query: q }),
  byModel: (q = {}) => j("/analytics/by-model", { query: q }),
  byProvider: (q = {}) => j("/analytics/by-provider", { query: q }),
  byDepartment: (q = {}) => j("/analytics/by-department", { query: q }),
  carbonTrend: (q = {}) => j("/analytics/carbon-trend", { query: q }),
  simulate: (body) => j("/analytics/simulate", { method: "POST", body }),
};

export const ingest = {
  events: (q = {}) => j("/ingest/events", { query: q }),
  event: (id) => j(`/ingest/events/${id}`),
  hardware: (q = {}) => j("/ingest/hardware", { query: q }),
};

export const optimize = {
  health: () => j("/optimize/health"),
  forecast: (region, hours = 24) => j(`/optimize/forecast/${encodeURIComponent(region)}`, { query: { hours } }),
  greenestHour: (region, hours = 24) => j(`/optimize/greenest-hour/${encodeURIComponent(region)}`, { query: { hours } }),
  currentCarbon: (region) => j(`/optimize/current-carbon/${encodeURIComponent(region)}`),
  predict: (body) => j("/optimize/predict", { method: "POST", body }),
  route: (body) => j("/optimize/route", { method: "POST", body }),
};
