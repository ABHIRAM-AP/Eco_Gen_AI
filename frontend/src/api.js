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

// Helper to get auth token from localStorage
function getAuthToken() {
  return localStorage.getItem("token");
}

// Check if user is authenticated
function isAuthenticated() {
  const token = getAuthToken();
  const userStr = localStorage.getItem("user");
  return !!token && !!userStr;
}

// Helper to make authenticated requests using the j() function pattern
async function authFetch(path, options = {} = {}) {
  const token = getAuthToken();
  const headers = {
    ...options.headers,
    "Accept": "application/json",
  };

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(BASE + path + qs(options.query), {
    ...options,
    headers,
  });

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const e = await response.json();
      detail = e.detail || detail;
    } catch {}
    throw new Error(`${response.status} ${detail}`);
  }
  return response.json();
}

// Base API call function with auth support
async function j(path, { method = "GET", body, query } = {}) {
  // If not authenticated, throw error
  if (!isAuthenticated()) {
    throw new Error("Not authenticated - please login first");
  }

  const token = getAuthToken();
  const headers = body
    ? { "Content-Type": "application/json", "Accept": "application/json" }
    : { "Accept": "application/json" };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(BASE + path + qs(query), {
    method,
    headers,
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

// Auth module exports
export const auth = {
  login: (email, password) => {
    const params = new URLSearchParams({ email, password });
    return fetch("/auth/login?" + params.toString(), {
      method: "POST",
      headers: { "Accept": "application/json" },
    }).then((res) => {
      if (!res.ok) {
        return res.json().then(e => { throw new Error(e.detail || "Login failed"); });
      }
      return res.json();
    });
  },
  logout: () => {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    return Promise.resolve();
  },
  me: () => {
    const token = getAuthToken();
    if (!token) throw new Error("Not authenticated");
    return authFetch("/auth/me");
  },
  verify: () => {
    const token = getAuthToken();
    if (!token) throw new Error("Not authenticated");
    return authFetch("/auth/verify");
  },
};

// Analytics module - uses j() with auth check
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

// Ingest module
export const ingest = {
  events: (q = {}) => j("/ingest/events", { query: q }),
  event: (id) => j(`/ingest/events/${id}`),
  hardware: (q = {}) => j("/ingest/hardware", { query: q }),
};

// Optimize module
export const optimize = {
  health: () => j("/optimize/health"),
  forecast: (region, hours = 24) => j(`/optimize/forecast/${encodeURIComponent(region)}`, { query: { hours } }),
  greenestHour: (region, hours = 24) => j(`/optimize/greenest-hour/${encodeURIComponent(region)}`, { query: { hours } }),
  currentCarbon: (region) => j(`/optimize/current-carbon/${encodeURIComponent(region)}`),
  predict: (body) => j("/optimize/predict", { method: "POST", body }),
  route: (body) => j("/optimize/route", { method: "POST", body }),
}

// Export helper functions for direct use
export { authFetch, getAuthToken, isAuthenticated };