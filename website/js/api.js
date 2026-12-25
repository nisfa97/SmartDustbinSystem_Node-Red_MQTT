/* REST API client for the Smart Dustbin Node-RED backend. */

window.DustbinAPI = (function () {
  const STORAGE_KEY = "smartdustbin_api_base";

  function getDefaultBase() {
    const proto = window.location.protocol === "https:" ? "https:" : "http:";
    const host = window.location.hostname || "127.0.0.1";
    return `${proto}//${host}:1880`;
  }

  function getBaseUrl() {
    const saved = localStorage.getItem(STORAGE_KEY);
    return (saved && saved.trim()) ? saved.trim().replace(/\/+$/, "") : getDefaultBase();
  }

  function setBaseUrl(url) {
    const cleaned = String(url || "").trim().replace(/\/+$/, "");
    if (cleaned) {
      localStorage.setItem(STORAGE_KEY, cleaned);
    } else {
      localStorage.removeItem(STORAGE_KEY);
    }
    return getBaseUrl();
  }

  function getWsUrl() {
    const base = getBaseUrl();
    return base.replace(/^http/i, "ws") + "/ws/dustbin";
  }

  async function request(path, options = {}) {
    const url = `${getBaseUrl()}${path}`;
    const headers = Object.assign({}, options.headers || {});
    if (options.body && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
    const opts = Object.assign({ cache: "no-store" }, options, { headers });
    const res = await fetch(url, opts);
    let json = null;
    try {
      json = await res.json();
    } catch (_) {
      json = null;
    }
    if (!res.ok) {
      const message = (json && json.error) ? json.error : `Request failed (${res.status})`;
      const err = new Error(message);
      err.status = res.status;
      err.payload = json;
      throw err;
    }
    return json;
  }

  return {
    getBaseUrl,
    setBaseUrl,
    getWsUrl,
    getHealth: () => request("/api/health"),
    getStatus: () => request("/api/status"),
    setMode: (mode) => request("/api/mode", { method: "POST", body: JSON.stringify({ mode }) }),
    commandLid: (action) => request("/api/lid", { method: "POST", body: JSON.stringify({ action }) }),
    commandOverride: (action) => request("/api/override", { method: "POST", body: JSON.stringify({ action }) }),
    getSettings: () => request("/api/settings"),
    saveSettings: (cfg) => request("/api/settings", { method: "PUT", body: JSON.stringify(cfg) }),
    getHistory: (params) => {
      const q = new URLSearchParams(params || {}).toString();
      return request(`/api/history${q ? "?" + q : ""}`);
    },
    getStats: () => request("/api/history/stats"),
    getEvents: (params) => {
      const q = new URLSearchParams(params || {}).toString();
      return request(`/api/events${q ? "?" + q : ""}`);
    },
  };
})();
