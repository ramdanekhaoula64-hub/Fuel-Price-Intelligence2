(function () {
  async function requestJson(url, options) {
    const opts = options || {};
    const headers = Object.assign({}, opts.headers || {});
    if (opts.body && !(opts.body instanceof FormData) && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
    const resp = await fetch(url, Object.assign({}, opts, { headers }));
    let data = null;
    const text = await resp.text();
    if (text) {
      try {
        data = JSON.parse(text);
      } catch (_e) {
        data = { detail: text };
      }
    }
    if (!resp.ok) {
      const msg = (data && (data.detail || data.message)) || `HTTP ${resp.status}`;
      throw new Error(msg);
    }
    return data;
  }

  function buildQuery(params) {
    const qs = new URLSearchParams();
    Object.keys(params || {}).forEach((k) => {
      const v = params[k];
      if (v !== undefined && v !== null && v !== "") {
        qs.set(k, String(v));
      }
    });
    const s = qs.toString();
    return s ? `?${s}` : "";
  }

  window.FPI_API = {
    getBootstrap: () => requestJson("/api/bootstrap"),
    syncMarkets: (companyId) =>
      requestJson("/api/sync", { method: "POST", body: JSON.stringify({ companyId: companyId || 0 }) }),

    getMarketPrices: (params) => requestJson(`/api/market-prices${buildQuery(params)}`),
    getMarketIntelligence: (params) => requestJson(`/api/market-intelligence${buildQuery(params)}`),
    runForecast: (payload) =>
      requestJson("/api/forecast", { method: "POST", body: JSON.stringify(payload) }),

    getCompany: (id) => requestJson(`/api/company/${id}`),
    createCompany: (payload) =>
      requestJson("/api/company", { method: "POST", body: JSON.stringify(payload) }),
    updateCompany: (id, payload) =>
      requestJson(`/api/company/${id}`, { method: "PUT", body: JSON.stringify(payload) }),

    addInventory: (companyId, body) =>
      requestJson(`/api/company/${companyId}/inventory`, { method: "POST", body: JSON.stringify(body) }),
    deleteInventory: (companyId, itemId) =>
      requestJson(`/api/company/${companyId}/inventory/${itemId}`, { method: "DELETE" }),

    addSupplier: (companyId, body) =>
      requestJson(`/api/company/${companyId}/suppliers`, { method: "POST", body: JSON.stringify(body) }),
    deleteSupplier: (companyId, itemId) =>
      requestJson(`/api/company/${companyId}/suppliers/${itemId}`, { method: "DELETE" }),

    addBuyer: (companyId, body) =>
      requestJson(`/api/company/${companyId}/buyers`, { method: "POST", body: JSON.stringify(body) }),
    deleteBuyer: (companyId, itemId) =>
      requestJson(`/api/company/${companyId}/buyers/${itemId}`, { method: "DELETE" }),

    addContract: (companyId, body) =>
      requestJson(`/api/company/${companyId}/contracts`, { method: "POST", body: JSON.stringify(body) }),
    deleteContract: (companyId, itemId) =>
      requestJson(`/api/company/${companyId}/contracts/${itemId}`, { method: "DELETE" }),

    upsertOpCosts: (companyId, body) =>
      requestJson(`/api/company/${companyId}/operational-costs`, { method: "PUT", body: JSON.stringify(body) }),

    previewImport: (file, targetTable) => {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("targetTable", targetTable);
      return requestJson("/api/import/preview", { method: "POST", body: fd });
    },
    commitImport: (payload) =>
      requestJson("/api/import/commit", { method: "POST", body: JSON.stringify(payload) }),

    getFinancialAnalysis: (companyId, market, country) =>
      requestJson(`/api/financial-analysis/${companyId || 0}${buildQuery({ market, country })}`),

    getNotifications: (params) => requestJson(`/api/notifications${buildQuery(params)}`),
    markNotificationsRead: (payload) =>
      requestJson("/api/notifications/mark-read", { method: "POST", body: JSON.stringify(payload) }),
    evaluateNotifications: (companyId) =>
      requestJson("/api/notifications/evaluate", { method: "POST", body: JSON.stringify({ companyId: companyId || 0 }) }),

    updateSettings: (payload) =>
      requestJson("/api/settings", { method: "PUT", body: JSON.stringify(payload) }),
    getBackups: () => requestJson("/api/backups"),
    createBackup: () => requestJson("/api/backups", { method: "POST" }),
    reportExportUrl: (params) => `/api/reports/export${buildQuery(params)}`,
  };
})();
