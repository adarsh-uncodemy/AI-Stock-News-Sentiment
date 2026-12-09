/**
 * API client for the AI Stock Market News Sentiment Analyzer backend.
 */
/**
 * Where is the backend?
 *  1. window.API_BASE_URL if you set it before this script loads
 *  2. same origin, when the page is served by the backend itself (http://127.0.0.1:8000/)
 *  3. otherwise http://<same host>:8000 (Live Server, python -m http.server, file://)
 */
function resolveApiBase() {
  if (window.API_BASE_URL) return String(window.API_BASE_URL);
  const { protocol, hostname, port } = window.location;
  if (protocol.startsWith("http") && port === "8000") return window.location.origin;
  const host = protocol.startsWith("http") && hostname ? hostname : "127.0.0.1";
  return `http://${host}:8000`;
}
const API_BASE = resolveApiBase().replace(/\/$/, "");
const DEFAULT_TIMEOUT_MS = 20000;

function getToken() {
  return localStorage.getItem("access_token");
}

async function apiRequest(path, options = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), options.timeout || DEFAULT_TIMEOUT_MS);
  const headers = {
    Accept: "application/json",
    ...(options.headers || {}),
  };
  if (options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  const token = getToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  try {
    const resp = await fetch(`${API_BASE}${path}`, {
      ...options,
      signal: controller.signal,
      headers,
    });

    // A 401 from login/register is just "wrong credentials" – show the server's message.
    // A 401 anywhere else means the session expired: clear it and go to the login page.
    const isCredentialCall = path === "/api/auth/login" || path === "/api/auth/register";
    if (resp.status === 401 && !isCredentialCall) {
      localStorage.removeItem("access_token");
      localStorage.removeItem("user_email");
      localStorage.removeItem("user_name");
      window.location.href = "login.html";
      const err = new Error("Session expired – please log in again");
      err.status = 401;
      throw err;
    }

    if (!resp.ok) {
      let detail = `HTTP ${resp.status}`;
      try {
        const body = await resp.json();
        detail = body.detail || body.message || detail;
        if (Array.isArray(detail)) {
          detail = detail.map((d) => d.msg || JSON.stringify(d)).join("; ");
        }
      } catch {
        /* ignore */
      }
      const err = new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
      err.status = resp.status;
      throw err;
    }

    const ct = resp.headers.get("content-type") || "";
    if (ct.includes("text/csv")) {
      return resp.text();
    }
    if (resp.status === 204) return null;
    return resp.json();
  } catch (err) {
    if (err.name === "AbortError") {
      throw new Error("The server took too long to respond. Please try again.");
    }
    if (err instanceof TypeError) {
      // fetch() rejects with TypeError when the server is unreachable / blocked by CORS
      throw new Error(`Cannot reach the backend at ${API_BASE}. Is it running?`);
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

async function getHealth() {
  return apiRequest("/health");
}

async function register(body) {
  return apiRequest("/api/auth/register", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

async function login(email, password) {
  return apiRequest("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

async function me() {
  return apiRequest("/api/auth/me");
}

async function listNews(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") qs.set(k, v);
  });
  const query = qs.toString() ? `?${qs}` : "";
  return apiRequest(`/api/news${query}`);
}

async function fetchNews(body) {
  return apiRequest("/api/news/fetch", {
    method: "POST",
    body: JSON.stringify(body),
    timeout: 90000,
  });
}

async function getDashboardSummary(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") qs.set(k, v);
  });
  const query = qs.toString() ? `?${qs}` : "";
  return apiRequest(`/api/dashboard/summary${query}`);
}

async function exportCsv(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") qs.set(k, v);
  });
  const query = qs.toString() ? `?${qs}` : "";
  return apiRequest(`/api/export.csv${query}`);
}

window.SentimentAPI = {
  getHealth,
  register,
  login,
  me,
  listNews,
  fetchNews,
  getDashboardSummary,
  exportCsv,
  API_BASE,
  getToken,
};
