(function () {
  const { t, applyDirection } = window.FPI_I18N;
  const api = window.FPI_API;
  const charts = window.FPI_CHARTS;

  const PAGES = [
    { id: "dashboard", labelKey: "nav_dashboard", icon: "grid" },
    { id: "monitor", labelKey: "nav_monitor", icon: "activity" },
    { id: "intelligence", labelKey: "nav_intelligence", icon: "sliders" },
    { id: "forecast", labelKey: "nav_forecast", icon: "trending" },
    { id: "trader", labelKey: "nav_trader", icon: "briefcase" },
    { id: "financial", labelKey: "nav_financial", icon: "dollar" },
    { id: "decisions", labelKey: "nav_decisions", icon: "shield" },
    { id: "notifications", labelKey: "nav_notifications", icon: "bell" },
    { id: "settings", labelKey: "nav_settings", icon: "settings" },
  ];

  const ICONS = {
    grid: '<svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>',
    activity: '<svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>',
    sliders: '<svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/></svg>',
    trending: '<svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/></svg>',
    briefcase: '<svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/></svg>',
    dollar: '<svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="1" x2="12" y2="23"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/></svg>',
    shield: '<svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
    bell: '<svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>',
    settings: '<svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
  };

  const state = {
    page: "dashboard",
    lang: "en",
    market: "USA",
    country: "US",
    currency: "USD",
    unit: "L",
    activeCompanyId: 0,
    bootstrap: null,
    companyDetail: null,
    traderTab: "company",
    traderModeNew: false,
    opCostProduct: "diesel",
    importPreview: null,
    importTargetTable: "market_prices",
    importFilename: "",
    monitorFilters: {
      market: "ALL",
      country: "ALL",
      product: "ALL",
      priceType: "ALL",
    },
    intelligenceParams: {
      product: "gasoline",
      priceType: "retail",
      compareMarket: "EUROPE",
      compareCountry: "FR",
      comparePriceType: "retail",
    },
    forecastParams: {
      product: "gasoline",
      priceType: "retail",
      horizonDays: 30,
    },
    forecastData: null,
    notifFilters: {
      category: "all",
      severity: "all",
      unreadOnly: false,
    },
    backups: [],
    syncing: false,
    knownUnreadNotificationIds: new Set(),
    notificationPollStarted: false,
    hasInitialNotificationSnapshot: false,
  };

  function esc(val) {
    return String(val === undefined || val === null ? "" : val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtNum(val, decimals) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    const d = decimals === undefined ? 2 : decimals;
    return Number(val).toLocaleString(undefined, {
      minimumFractionDigits: d,
      maximumFractionDigits: d,
    });
  }

  function toast(message, isError) {
    const container = document.getElementById("toast-container");
    if (!container) return;
    const node = document.createElement("div");
    node.className = `toast${isError ? " error" : ""}`;
    node.textContent = message;
    container.appendChild(node);
    setTimeout(() => {
      node.remove();
    }, 4200);
  }

  function openModal(title, bodyHtml, confirmLabel, onConfirm) {
    const overlay = document.getElementById("modal-overlay");
    document.getElementById("modal-title").textContent = title;
    document.getElementById("modal-body").innerHTML = bodyHtml;
    const footer = document.getElementById("modal-footer");
    footer.innerHTML = "";

    const cancelBtn = document.createElement("button");
    cancelBtn.type = "button";
    cancelBtn.className = "skeuo-btn-secondary";
    cancelBtn.textContent = t(state.lang, "cancel");
    cancelBtn.addEventListener("click", closeModal);
    footer.appendChild(cancelBtn);

    if (onConfirm) {
      const okBtn = document.createElement("button");
      okBtn.type = "button";
      okBtn.className = "skeuo-btn-danger";
      okBtn.textContent = confirmLabel || t(state.lang, "confirm");
      okBtn.addEventListener("click", async () => {
        closeModal();
        await onConfirm();
      });
      footer.appendChild(okBtn);
    }

    overlay.classList.remove("hidden");
  }

  function closeModal() {
    document.getElementById("modal-overlay").classList.add("hidden");
  }

  function getCountriesForMarket(marketCode) {
    const list = (state.bootstrap && state.bootstrap.countries) || [];
    if (!marketCode || marketCode === "ALL") return list;
    return list.filter((c) => c.market_code === marketCode);
  }

  function severityTagClass(sev) {
    const s = String(sev || "").toLowerCase();
    if (s === "critical" || s === "bearish" || s === "sell") return "tag-crimson";
    if (s === "high" || s === "partial buy" || s === "partial sell" || s === "hold") return "tag-amber";
    if (s === "low" || s === "buy" || s === "bullish" || s === "connected") return "tag-emerald";
    return "tag-slate";
  }

  function actionTagClass(action) {
    const a = String(action || "").toUpperCase();
    if (a === "BUY" || a === "PARTIAL BUY") return "tag-emerald";
    if (a === "SELL" || a === "PARTIAL SELL") return "tag-amber";
    if (a === "HOLD") return "tag-slate";
    return "tag";
  }

  function syncTopbarAndSidebar() {
    applyDirection(state.lang);
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      el.textContent = t(state.lang, el.getAttribute("data-i18n"));
    });

    const searchInput = document.getElementById("topbar-search");
    if (searchInput) searchInput.placeholder = t(state.lang, "searchPlaceholder");

    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-lang") === state.lang);
    });

    // Sidebar nav items
    const nav = document.getElementById("sidebar-nav");
    const unread = (state.bootstrap && state.bootstrap.unreadNotifications) || 0;
    nav.innerHTML = PAGES.map((p) => {
      const activeCls = state.page === p.id ? " skeuo-nav-active" : "";
      const badge =
        p.id === "notifications" && unread > 0
          ? `<span class="nav-unread-count">${unread}</span>`
          : "";
      return `
        <button type="button" class="nav-item${activeCls}" data-nav-page="${p.id}">
          <span class="nav-item-main">${ICONS[p.icon]}<span>${esc(t(state.lang, p.labelKey))}</span></span>
          ${badge}
        </button>
      `;
    }).join("");

    nav.querySelectorAll("[data-nav-page]").forEach((btn) => {
      btn.addEventListener("click", () => {
        navigate(btn.getAttribute("data-nav-page"));
        toggleMobileSidebar(false);
      });
    });

    // Bell badge
    const bellBadge = document.getElementById("bell-badge");
    if (unread > 0) {
      bellBadge.textContent = String(unread);
      bellBadge.classList.remove("hidden");
    } else {
      bellBadge.classList.add("hidden");
    }

    // Company selector
    const compSelect = document.getElementById("sidebar-company-select");
    const companies = (state.bootstrap && state.bootstrap.companies) || [];
    if (companies.length === 0) {
      compSelect.innerHTML = `<option value="0">${esc(t(state.lang, "noCompany"))}</option>`;
      state.activeCompanyId = 0;
    } else {
      if (!companies.some((c) => c.id === state.activeCompanyId)) {
        state.activeCompanyId = companies[0].id;
      }
      compSelect.innerHTML = companies
        .map((c) => `<option value="${c.id}"${c.id === state.activeCompanyId ? " selected" : ""}>${esc(c.name)} (${esc(c.country)})</option>`)
        .join("");
    }

    // Market & Country selectors
    const mktSelect = document.getElementById("global-market-select");
    const markets = (state.bootstrap && state.bootstrap.markets) || [];
    mktSelect.innerHTML = markets
      .map((m) => `<option value="${esc(m.code)}"${m.code === state.market ? " selected" : ""}>${esc(m.code)}</option>`)
      .join("");

    const cntSelect = document.getElementById("global-country-select");
    const countries = getCountriesForMarket(state.market);
    if (countries.length && !countries.some((c) => c.code === state.country)) {
      state.country = countries[0].code;
    }
    cntSelect.innerHTML = countries
      .map((c) => `<option value="${esc(c.code)}"${c.code === state.country ? " selected" : ""}>${esc(c.code)} — ${esc(c[`name_${state.lang}`] || c.name_en)}</option>`)
      .join("");

    document.getElementById("global-currency-select").value = state.currency;
    document.getElementById("global-unit-select").value = state.unit;

    const syncTs = document.getElementById("sidebar-sync-timestamp");
    if (syncTs && state.bootstrap && state.bootstrap.lastSyncCheckAt) {
      syncTs.textContent = `Last check: ${state.bootstrap.lastSyncCheckAt.slice(0, 19).replace("T", " ")} UTC`;
    }
  }

  function toggleMobileSidebar(open) {
    const sb = document.getElementById("sidebar");
    const bd = document.getElementById("sidebar-backdrop");
    if (open) {
      sb.classList.add("open");
      bd.classList.remove("hidden");
    } else {
      sb.classList.remove("open");
      bd.classList.add("hidden");
    }
  }

  async function refreshBootstrap(preserveUserCurrency) {
    const prevCur = state.currency;
    const prevUnit = state.unit;
    state.bootstrap = await api.getBootstrap();
    if (!preserveUserCurrency && state.bootstrap.settings) {
      state.lang = state.bootstrap.settings.language || state.lang;
      state.currency = state.bootstrap.settings.preferred_currency || state.currency;
      state.unit = state.bootstrap.settings.preferred_unit || state.unit;
      state.market = state.bootstrap.settings.default_market || state.market;
    } else {
      state.currency = prevCur;
      state.unit = prevUnit;
    }
    syncTopbarAndSidebar();
  }

  async function navigate(pageId) {
    state.page = pageId;
    syncTopbarAndSidebar();
    await renderCurrentPage();
  }

  async function renderCurrentPage() {
    const main = document.getElementById("main-content");
    main.innerHTML = `<div class="skeuo-card"><div class="empty-state">Loading ${esc(t(state.lang, "nav_" + state.page))}...</div></div>`;
    try {
      if (state.page === "dashboard") await renderDashboard(main);
      else if (state.page === "monitor") await renderMarketMonitor(main);
      else if (state.page === "intelligence") await renderMarketIntelligence(main);
      else if (state.page === "forecast") await renderForecastPage(main);
      else if (state.page === "trader") await renderTraderProfile(main);
      else if (state.page === "financial") await renderFinancialAnalysis(main);
      else if (state.page === "decisions") await renderDecisionCenter(main);
      else if (state.page === "notifications") await renderNotifications(main);
      else if (state.page === "settings") await renderSettings(main);
    } catch (err) {
      main.innerHTML = `<div class="notice-banner danger"><span>${esc(err.message)}</span></div>`;
    }
  }

  function exportBarHtml() {
    const base = {
      companyId: state.activeCompanyId,
      market: state.market,
      country: state.country,
      product: "gasoline",
      priceType: "retail",
      currency: state.currency,
      unit: state.unit,
    };
    return `
      <a class="skeuo-btn-secondary" href="${esc(api.reportExportUrl(Object.assign({}, base, { format: "pdf" })))}">${esc(t(state.lang, "exportPdf"))}</a>
      <a class="skeuo-btn-secondary" href="${esc(api.reportExportUrl(Object.assign({}, base, { format: "xlsx" })))}">${esc(t(state.lang, "exportExcel"))}</a>
      <a class="skeuo-btn-secondary" href="${esc(api.reportExportUrl(Object.assign({}, base, { format: "csv" })))}">${esc(t(state.lang, "exportCsv"))}</a>
    `;
  }

  // --- PAGE 1: DASHBOARD ---
  async function renderDashboard(main) {
    const [pricesRes, fcRes, finRes, notifRes] = await Promise.all([
      api.getMarketPrices({ markets: state.market, countries: state.country, currency: state.currency, unit: state.unit }),
      api.runForecast({ market: state.market, country: state.country, product: "gasoline", priceType: "retail", currency: state.currency, unit: state.unit, horizonDays: 30 }).catch(() => null),
      api.getFinancialAnalysis(state.activeCompanyId, state.market, state.country).catch(() => null),
      api.getNotifications({ unreadOnly: false }),
    ]);

    const snaps = pricesRes.latestSnapshots || [];
    const gasSnap = snaps.find((s) => s.product_code === "gasoline");
    const dieselSnap = snaps.find((s) => s.product_code === "diesel");
    const fin = finRes ? finRes.financial : null;
    const risks = finRes ? finRes.risks || [] : [];
    const recs = finRes && finRes.decisions ? finRes.decisions.recommendations || [] : [];
    const alerts = (notifRes.items || []).slice(0, 4);

    const baseSc = fcRes && fcRes.scenarios ? fcRes.scenarios.find((s) => s.type === "base") : null;

    main.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">${esc(t(state.lang, "nav_dashboard"))}</h1>
          <p class="page-subtitle">${esc(state.market)} · ${esc(state.country)} · ${esc(state.currency)}/${esc(state.unit)}</p>
        </div>
        <div class="page-actions">
          ${exportBarHtml()}
        </div>
      </div>

      ${snaps.length === 0 ? `<div class="notice-banner"><span>${esc(t(state.lang, "noDataYet"))}</span></div>` : ""}

      <div class="grid-kpi">
        <div class="skeuo-card kpi-card">
          <span class="kpi-label">${esc(t(state.lang, "gasoline"))} (${esc(t(state.lang, "latestBenchmark"))})</span>
          <span class="kpi-value">${gasSnap ? `${fmtNum(gasSnap.normalized_price, 3)} ${esc(state.currency)}/${esc(state.unit)}` : "—"}</span>
          <span class="kpi-meta">${gasSnap ? `${esc(gasSnap.price_type)} · ${esc(gasSnap.observation_date)} (${gasSnap.pct_change >= 0 ? "+" : ""}${fmtNum(gasSnap.pct_change, 2)}%)` : "No series"}</span>
        </div>
        <div class="skeuo-card kpi-card">
          <span class="kpi-label">${esc(t(state.lang, "diesel"))} (${esc(t(state.lang, "latestBenchmark"))})</span>
          <span class="kpi-value">${dieselSnap ? `${fmtNum(dieselSnap.normalized_price, 3)} ${esc(state.currency)}/${esc(state.unit)}` : "—"}</span>
          <span class="kpi-meta">${dieselSnap ? `${esc(dieselSnap.price_type)} · ${esc(dieselSnap.observation_date)} (${dieselSnap.pct_change >= 0 ? "+" : ""}${fmtNum(dieselSnap.pct_change, 2)}%)` : "No series"}</span>
        </div>
        <div class="skeuo-card kpi-card">
          <span class="kpi-label">${esc(t(state.lang, "forecast30d"))}</span>
          <span class="kpi-value">${baseSc ? `${fmtNum(baseSc.endPrice, 3)} ${esc(state.currency)}/${esc(state.unit)}` : "—"}</span>
          <span class="kpi-meta">${baseSc ? `${baseSc.pctChange >= 0 ? "+" : ""}${fmtNum(baseSc.pctChange, 2)}% · ${esc(fcRes.selectedModel)}` : esc(fcRes && fcRes.limitationMessage ? fcRes.limitationMessage : "Awaiting data")}</span>
        </div>
        <div class="skeuo-card kpi-card">
          <span class="kpi-label">${esc(t(state.lang, "availableLiquidity"))}</span>
          <span class="kpi-value">${fin && fin.hasCompanyProfile ? `${fmtNum(fin.availableLiquidity, 0)} ${esc(fin.currency)}` : "—"}</span>
          <span class="kpi-meta">${fin && fin.hasCompanyProfile ? `${risks.length} ${esc(t(state.lang, "activeRisks"))}` : esc(t(state.lang, "noCompany"))}</span>
        </div>
      </div>

      <div class="grid-2-1">
        <div class="skeuo-card">
          <div class="section-heading">
            <span>${esc(state.country)} Fuel Price History</span>
            <button type="button" class="skeuo-btn-secondary" id="dash-go-monitor">${esc(t(state.lang, "nav_monitor"))}</button>
          </div>
          <div id="dash-trend-chart" class="chart-box"></div>
        </div>

        <div class="skeuo-card">
          <div class="section-heading">
            <span>${esc(t(state.lang, "nav_notifications"))}</span>
            <button type="button" class="skeuo-btn-secondary" id="dash-go-notifs">${esc(t(state.lang, "openRelated"))}</button>
          </div>
          <div class="list-stack">
            ${
              alerts.length === 0
                ? `<div class="empty-state">No alerts triggered.</div>`
                : alerts
                    .map(
                      (a) => `
                  <div class="row-item">
                    <div>
                      <div style="font-weight:600; font-size:13px;">${esc(a.title)}</div>
                      <div style="font-size:12px; color:var(--ink-secondary); margin-top:2px;">${esc(a.description)}</div>
                    </div>
                    <span class="tag ${severityTagClass(a.severity)}">${esc(a.severity)}</span>
                  </div>
                `
                    )
                    .join("")
            }
          </div>
        </div>
      </div>

      <div class="grid-2">
        <div class="skeuo-card">
          <div class="section-heading">
            <span>${esc(t(state.lang, "nav_decisions"))}</span>
            <button type="button" class="skeuo-btn-secondary" id="dash-go-decisions">${esc(t(state.lang, "openRelated"))}</button>
          </div>
          ${
            !fin || !fin.hasCompanyProfile
              ? `<div class="skeuo-recessed"><div>${esc(t(state.lang, "createProfilePrompt"))}</div><button type="button" class="skeuo-btn-bronze" style="margin-top:10px;" id="dash-go-trader">${esc(t(state.lang, "openTraderProfile"))}</button></div>`
              : recs
                  .map(
                    (r) => `
                <div class="row-item" style="margin-bottom:8px;">
                  <div>
                    <div style="font-weight:700;">${esc(r.productCode.toUpperCase())} — ${esc(r.timeWindow)}</div>
                    <div style="font-size:12px; color:var(--ink-secondary); margin-top:3px;">${esc((r.reasons && r.reasons[0]) || "")}</div>
                  </div>
                  <span class="tag ${actionTagClass(r.action)}">${esc(r.action)}</span>
                </div>
              `
                  )
                  .join("")
          }
        </div>

        <div class="skeuo-card">
          <div class="section-heading">
            <span>Risk Monitor Summary</span>
            <span class="tag">${risks.length} flagged</span>
          </div>
          ${
            risks.length === 0
              ? `<div class="empty-state">No elevated risks detected for the active scope.</div>`
              : `<div class="list-stack">${risks
                  .slice(0, 4)
                  .map(
                    (rk) => `
                  <div class="row-item">
                    <div>
                      <div style="font-weight:600;">${esc(rk.category)} · ${esc(rk.affectedEntity)}</div>
                      <div style="font-size:12px; color:var(--ink-secondary);">${esc(rk.metricValue || rk.explanation)}</div>
                    </div>
                    <span class="tag ${severityTagClass(rk.severity)}">${esc(rk.severity)}</span>
                  </div>
                `
                  )
                  .join("")}</div>`
          }
        </div>
      </div>
    `;

    charts.renderPlotlyFigure("dash-trend-chart", pricesRes.timeSeriesFigure, t(state.lang, "noDataYet"));
    document.getElementById("dash-go-monitor").addEventListener("click", () => navigate("monitor"));
    document.getElementById("dash-go-notifs").addEventListener("click", () => navigate("notifications"));
    document.getElementById("dash-go-decisions").addEventListener("click", () => navigate("decisions"));
    const trBtn = document.getElementById("dash-go-trader");
    if (trBtn) trBtn.addEventListener("click", () => navigate("trader"));
  }

  // --- PAGE 2: MARKET MONITOR ---
  async function renderMarketMonitor(main) {
    const mf = state.monitorFilters;
    const params = {
      markets: mf.market === "ALL" ? "" : mf.market,
      countries: mf.country === "ALL" ? "" : mf.country,
      products: mf.product === "ALL" ? "" : mf.product,
      priceTypes: mf.priceType === "ALL" ? "" : mf.priceType,
      currency: state.currency,
      unit: state.unit,
    };
    const res = await api.getMarketPrices(params);
    const snaps = res.latestSnapshots || [];
    const countries = getCountriesForMarket(mf.market);
    const fxUsed = (res.context && res.context.fxRatesUsed) || [];

    main.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">${esc(t(state.lang, "nav_monitor"))}</h1>
          <p class="page-subtitle">Normalized across ${esc(state.currency)}/${esc(state.unit)} with strict price-basis labeling.</p>
        </div>
        <div class="page-actions">${exportBarHtml()}</div>
      </div>

      <div class="notice-banner">
        <span><strong>Price Basis Notice:</strong> Retail pump prices include excise taxes and VAT; never compare retail directly against wholesale, ex-tax, or NY Harbor spot prices without checking the Price Type badge.</span>
      </div>

      <div class="skeuo-card">
        <div class="filter-bar">
          <div class="field-group" style="min-width:140px;">
            <label class="field-label">Market Region</label>
            <select id="mm-market" class="skeuo-select">
              <option value="ALL"${mf.market === "ALL" ? " selected" : ""}>All Markets</option>
              ${(state.bootstrap.markets || []).map((m) => `<option value="${esc(m.code)}"${mf.market === m.code ? " selected" : ""}>${esc(m.name_en)}</option>`).join("")}
            </select>
          </div>
          <div class="field-group" style="min-width:170px;">
            <label class="field-label">Country</label>
            <select id="mm-country" class="skeuo-select">
              <option value="ALL"${mf.country === "ALL" ? " selected" : ""}>All Countries</option>
              ${countries.map((c) => `<option value="${esc(c.code)}"${mf.country === c.code ? " selected" : ""}>${esc(c.code)} — ${esc(c.name_en)}</option>`).join("")}
            </select>
          </div>
          <div class="field-group" style="min-width:130px;">
            <label class="field-label">Product</label>
            <select id="mm-product" class="skeuo-select">
              <option value="ALL"${mf.product === "ALL" ? " selected" : ""}>All Products</option>
              <option value="gasoline"${mf.product === "gasoline" ? " selected" : ""}>Gasoline</option>
              <option value="diesel"${mf.product === "diesel" ? " selected" : ""}>Diesel</option>
            </select>
          </div>
          <div class="field-group" style="min-width:140px;">
            <label class="field-label">Price Type</label>
            <select id="mm-pricetype" class="skeuo-select">
              <option value="ALL"${mf.priceType === "ALL" ? " selected" : ""}>All Types</option>
              ${["retail", "spot", "ex_tax", "wholesale", "import", "benchmark", "contract"]
                .map((pt) => `<option value="${pt}"${mf.priceType === pt ? " selected" : ""}>${pt}</option>`)
                .join("")}
            </select>
          </div>
          <button type="button" class="skeuo-btn-bronze" id="mm-apply">Apply Filters</button>
        </div>
      </div>

      <div class="grid-2">
        <div class="skeuo-card">
          <div id="mm-ts-chart" class="chart-box-tall"></div>
        </div>
        <div class="skeuo-card">
          <div id="mm-bar-chart" class="chart-box-tall"></div>
        </div>
      </div>

      ${
        fxUsed.length
          ? `<div class="skeuo-recessed" style="font-size:12px;"><strong>FX Rates Applied:</strong> ${fxUsed
              .map((f) => `${esc(f.pair)} = ${fmtNum(f.rate, 5)} (${esc(f.date)}, ${esc(f.source)})`)
              .join(" · ")}</div>`
          : ""
      }

      <div class="skeuo-card">
        <div class="section-heading"><span>Latest Market Observations (${snaps.length})</span></div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Country</th>
                <th>Market</th>
                <th>Product</th>
                <th>Price Type</th>
                <th>Normalized Price</th>
                <th>Original Quote</th>
                <th>Period Δ</th>
                <th>Observation Date</th>
                <th>Source</th>
              </tr>
            </thead>
            <tbody>
              ${
                snaps.length === 0
                  ? `<tr><td colspan="9" class="empty-state">${esc(t(state.lang, "noDataYet"))}</td></tr>`
                  : snaps
                      .map(
                        (s) => `
                  <tr>
                    <td><strong>${esc(s.country_code)}</strong></td>
                    <td>${esc(s.market_code)}</td>
                    <td>${esc(s.product_code.toUpperCase())}</td>
                    <td><span class="tag tag-slate">${esc(s.price_type)}</span></td>
                    <td class="mono"><strong>${fmtNum(s.normalized_price, 4)} ${esc(s.normalized_currency)}/${esc(s.normalized_unit)}</strong></td>
                    <td class="mono">${fmtNum(s.price, 4)} ${esc(s.currency)}/${esc(s.unit)}</td>
                    <td class="mono" style="color:${s.pct_change > 0 ? "var(--semantic-crimson)" : s.pct_change < 0 ? "var(--semantic-emerald)" : "inherit"};">${s.pct_change >= 0 ? "+" : ""}${fmtNum(s.pct_change, 2)}%</td>
                    <td class="mono">${esc(s.observation_date)}</td>
                    <td>${esc(s.source_code)}</td>
                  </tr>
                `
                      )
                      .join("")
              }
            </tbody>
          </table>
        </div>
      </div>
    `;

    charts.renderPlotlyFigure("mm-ts-chart", res.timeSeriesFigure, t(state.lang, "noDataYet"));
    charts.renderPlotlyFigure("mm-bar-chart", res.comparisonFigure, t(state.lang, "noDataYet"));

    document.getElementById("mm-market").addEventListener("change", (e) => {
      state.monitorFilters.market = e.target.value;
      state.monitorFilters.country = "ALL";
      renderCurrentPage();
    });
    document.getElementById("mm-apply").addEventListener("click", () => {
      state.monitorFilters.market = document.getElementById("mm-market").value;
      state.monitorFilters.country = document.getElementById("mm-country").value;
      state.monitorFilters.product = document.getElementById("mm-product").value;
      state.monitorFilters.priceType = document.getElementById("mm-pricetype").value;
      renderCurrentPage();
    });
  }

  // --- PAGE 3: MARKET INTELLIGENCE ---
  async function renderMarketIntelligence(main) {
    const ip = state.intelligenceParams;
    const res = await api.getMarketIntelligence({
      market: state.market,
      country: state.country,
      product: ip.product,
      priceType: ip.priceType,
      compareMarket: ip.compareMarket,
      compareCountry: ip.compareCountry,
      comparePriceType: ip.comparePriceType,
      currency: state.currency,
      unit: state.unit,
    });

    const desc = res.descriptive;
    const trend = res.trend;
    const vol = res.volatility;
    const anomalies = res.anomalies || [];
    const comp = res.comparison || {};
    const cmpCountries = getCountriesForMarket(ip.compareMarket);

    main.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">${esc(t(state.lang, "nav_intelligence"))}</h1>
          <p class="page-subtitle">SciPy statistical analytics, IsolationForest anomaly detection & cross-market correlations (Python).</p>
        </div>
      </div>

      <div class="skeuo-card">
        <div class="filter-bar">
          <div class="field-group">
            <label class="field-label">Primary Product</label>
            <select id="mi-prod" class="skeuo-select">
              <option value="gasoline"${ip.product === "gasoline" ? " selected" : ""}>Gasoline</option>
              <option value="diesel"${ip.product === "diesel" ? " selected" : ""}>Diesel</option>
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">Primary Basis</label>
            <select id="mi-pt" class="skeuo-select">
              ${["retail", "spot", "ex_tax", "wholesale"].map((pt) => `<option value="${pt}"${ip.priceType === pt ? " selected" : ""}>${pt}</option>`).join("")}
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">Benchmark Market</label>
            <select id="mi-cm" class="skeuo-select">
              ${(state.bootstrap.markets || []).map((m) => `<option value="${esc(m.code)}"${ip.compareMarket === m.code ? " selected" : ""}>${esc(m.code)}</option>`).join("")}
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">Benchmark Country</label>
            <select id="mi-cc" class="skeuo-select">
              ${cmpCountries.map((c) => `<option value="${esc(c.code)}"${ip.compareCountry === c.code ? " selected" : ""}>${esc(c.code)} — ${esc(c.name_en)}</option>`).join("")}
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">Benchmark Basis</label>
            <select id="mi-cpt" class="skeuo-select">
              ${["retail", "spot", "ex_tax", "wholesale"].map((pt) => `<option value="${pt}"${ip.comparePriceType === pt ? " selected" : ""}>${pt}</option>`).join("")}
            </select>
          </div>
          <button type="button" class="skeuo-btn-bronze" id="mi-run">Analyze</button>
        </div>
      </div>

      ${res.priceTypeMismatchWarning ? `<div class="notice-banner"><span>${esc(res.priceTypeMismatchWarning)}</span></div>` : ""}

      <div class="skeuo-card">
        <div id="mi-plotly-chart" class="chart-box-tall"></div>
      </div>

      <div class="grid-3">
        <div class="skeuo-card">
          <div class="section-heading"><span>Descriptive Statistics</span></div>
          ${
            !desc
              ? `<div class="empty-state">No observations found.</div>`
              : `
            <div class="list-stack" style="font-size:12.5px;">
              <div class="row-item"><span>Observations</span><strong class="mono">${desc.count}</strong></div>
              <div class="row-item"><span>Latest (${esc(desc.latestDate)})</span><strong class="mono">${fmtNum(desc.latestPrice, 4)} ${esc(state.currency)}/${esc(state.unit)}</strong></div>
              <div class="row-item"><span>Mean / Median</span><strong class="mono">${fmtNum(desc.mean, 4)} / ${fmtNum(desc.median, 4)}</strong></div>
              <div class="row-item"><span>Min / Max</span><strong class="mono">${fmtNum(desc.min, 4)} / ${fmtNum(desc.max, 4)}</strong></div>
              <div class="row-item"><span>Std Dev / IQR</span><strong class="mono">${fmtNum(desc.stdDev, 4)} / ${fmtNum(desc.iqr, 4)}</strong></div>
            </div>
          `
          }
        </div>

        <div class="skeuo-card">
          <div class="section-heading"><span>Trend & Volatility</span></div>
          ${
            !trend
              ? `<div class="empty-state">Need at least 3 observations.</div>`
              : `
            <div class="list-stack" style="font-size:12.5px;">
              <div class="row-item"><span>Direction & Strength</span><span class="tag tag-slate">${esc(trend.direction)} · ${esc(trend.strength)}</span></div>
              <div class="row-item"><span>Linear Slope / R²</span><strong class="mono">${fmtNum(trend.slopePerStep, 5)} / ${fmtNum(trend.rSquared, 3)}</strong></div>
              <div class="row-item"><span>Short / Med / Long Δ</span><strong class="mono">${fmtNum(trend.shortTermChangePct, 1)}% / ${fmtNum(trend.mediumTermChangePct, 1)}% / ${fmtNum(trend.longTermChangePct, 1)}%</strong></div>
              <div class="row-item"><span>Period / Annual Vol</span><strong class="mono">${vol ? `${fmtNum(vol.periodVolatilityPct, 2)}% / ${fmtNum(vol.annualizedVolatilityPct, 2)}%` : "—"}</strong></div>
              <div class="row-item"><span>Coeff. of Variation</span><strong class="mono">${vol ? `${fmtNum(vol.coefficientOfVariationPct, 2)}%` : "—"}</strong></div>
            </div>
          `
          }
        </div>

        <div class="skeuo-card">
          <div class="section-heading"><span>Cross-Market & Fuel Correlation</span></div>
          <div class="list-stack" style="font-size:12.5px;">
            <div class="row-item"><span>Latest Spread (${esc(state.country)} - ${esc(ip.compareCountry)})</span><strong class="mono">${comp.spread !== null && comp.spread !== undefined ? `${fmtNum(comp.spread, 4)} ${esc(state.currency)}/${esc(state.unit)}` : "—"}</strong></div>
            <div class="row-item"><span>Cross Pearson / Spearman / Kendall</span><strong class="mono">${comp.crossCorrelation ? `${comp.crossCorrelation.pearson} / ${comp.crossCorrelation.spearman} / ${comp.crossCorrelation.kendall}` : "—"}</strong></div>
            <div class="row-item"><span>Gasoline vs Diesel Corr (r)</span><strong class="mono">${comp.fuelCorrelation ? `${comp.fuelCorrelation.pearson} (${comp.fuelCorrelation.alignedObservations} pts)` : "—"}</strong></div>
            <div class="skeuo-recessed" style="font-size:12px;">${esc(comp.crossCorrelation ? comp.crossCorrelation.interpretation : "")}</div>
          </div>
        </div>
      </div>

      <div class="skeuo-card">
        <div class="section-heading"><span>Detected Anomalies (IsolationForest + Z-Score + IQR)</span><span class="tag">${anomalies.length} detected</span></div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr><th>Date</th><th>Price</th><th>Z-Score</th><th>Isolation Score</th><th>Methods</th><th>Explanation</th></tr>
            </thead>
            <tbody>
              ${
                anomalies.length === 0
                  ? `<tr><td colspan="6" class="empty-state">No statistically significant anomalies detected in this series.</td></tr>`
                  : anomalies
                      .map(
                        (a) => `
                  <tr>
                    <td class="mono">${esc(a.date)}</td>
                    <td class="mono">${fmtNum(a.price, 4)} ${esc(state.currency)}/${esc(state.unit)}</td>
                    <td class="mono">${fmtNum(a.zScore, 2)}</td>
                    <td class="mono">${fmtNum(a.isolationScore, 3)}</td>
                    <td><span class="tag tag-crimson">${esc(a.method)}</span></td>
                    <td>${esc(a.reason)}</td>
                  </tr>
                `
                      )
                      .join("")
              }
            </tbody>
          </table>
        </div>
      </div>
    `;

    charts.renderPlotlyFigure("mi-plotly-chart", res.plotlyFigure, t(state.lang, "noDataYet"));

    document.getElementById("mi-cm").addEventListener("change", (e) => {
      state.intelligenceParams.compareMarket = e.target.value;
      const list = getCountriesForMarket(e.target.value);
      if (list.length) state.intelligenceParams.compareCountry = list[0].code;
      renderCurrentPage();
    });
    document.getElementById("mi-run").addEventListener("click", () => {
      state.intelligenceParams.product = document.getElementById("mi-prod").value;
      state.intelligenceParams.priceType = document.getElementById("mi-pt").value;
      state.intelligenceParams.compareMarket = document.getElementById("mi-cm").value;
      state.intelligenceParams.compareCountry = document.getElementById("mi-cc").value;
      state.intelligenceParams.comparePriceType = document.getElementById("mi-cpt").value;
      renderCurrentPage();
    });
  }

  // --- PAGE 4: FORECAST & SCENARIOS ---
  async function renderForecastPage(main) {
    const fp = state.forecastParams;
    const res = await api.runForecast({
      market: state.market,
      country: state.country,
      product: fp.product,
      priceType: fp.priceType,
      currency: state.currency,
      unit: state.unit,
      horizonDays: fp.horizonDays,
    });
    state.forecastData = res;

    main.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">${esc(t(state.lang, "nav_forecast"))}</h1>
          <p class="page-subtitle">Chronological walk-forward backtesting across Statsmodels, Scikit-learn & XGBoost + 500-path Monte Carlo.</p>
        </div>
      </div>

      <div class="skeuo-card">
        <div class="filter-bar">
          <div class="field-group">
            <label class="field-label">Product</label>
            <select id="fc-prod" class="skeuo-select">
              <option value="gasoline"${fp.product === "gasoline" ? " selected" : ""}>Gasoline</option>
              <option value="diesel"${fp.product === "diesel" ? " selected" : ""}>Diesel</option>
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">Price Type</label>
            <select id="fc-pt" class="skeuo-select">
              ${["retail", "spot", "ex_tax", "wholesale"].map((pt) => `<option value="${pt}"${fp.priceType === pt ? " selected" : ""}>${pt}</option>`).join("")}
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">Horizon</label>
            <select id="fc-horizon" class="skeuo-select">
              ${[14, 30, 60].map((d) => `<option value="${d}"${fp.horizonDays === d ? " selected" : ""}>${d} Days</option>`).join("")}
            </select>
          </div>
          <button type="button" class="skeuo-btn-bronze" id="fc-run">${esc(t(state.lang, "runForecast"))}</button>
        </div>
      </div>

      ${res.limitationMessage ? `<div class="notice-banner"><span>${esc(res.limitationMessage)}</span></div>` : ""}

      ${
        res.sufficientData
          ? `
        <div class="grid-kpi">
          <div class="skeuo-card kpi-card">
            <span class="kpi-label">Selected Winner</span>
            <span class="kpi-value" style="font-size:16px;">${esc(res.selectedModel)}</span>
            <span class="kpi-meta">${esc(res.dataFrequency)} cadence · ${res.observationsUsed} obs</span>
          </div>
          <div class="skeuo-card kpi-card">
            <span class="kpi-label">Backtest RMSE</span>
            <span class="kpi-value">${fmtNum(res.bestMetrics.rmse, 4)}</span>
            <span class="kpi-meta">${esc(res.currency)}/${esc(res.unit)}</span>
          </div>
          <div class="skeuo-card kpi-card">
            <span class="kpi-label">Backtest MAE</span>
            <span class="kpi-value">${fmtNum(res.bestMetrics.mae, 4)}</span>
            <span class="kpi-meta">${esc(res.validationMethod)}</span>
          </div>
          <div class="skeuo-card kpi-card">
            <span class="kpi-label">Backtest MAPE</span>
            <span class="kpi-value">${fmtNum(res.bestMetrics.mape, 2)}%</span>
            <span class="kpi-meta">Out-of-sample error</span>
          </div>
        </div>

        <div class="skeuo-recessed" style="font-size:13px;">
          <strong>Selection Rationale:</strong> ${esc(res.selectionReason)}
        </div>

        <div class="skeuo-card">
          <div id="fc-plotly-chart" class="chart-box-tall"></div>
        </div>

        <div class="grid-3">
          ${(res.scenarios || [])
            .map(
              (sc) => `
            <div class="skeuo-card">
              <div class="section-heading">
                <span>${esc(sc.type.toUpperCase())} Scenario</span>
                <span class="tag ${severityTagClass(sc.type)}">${sc.pctChange >= 0 ? "+" : ""}${fmtNum(sc.pctChange, 2)}%</span>
              </div>
              <div class="mono" style="font-size:19px; font-weight:600; margin-bottom:10px;">
                End: ${fmtNum(sc.endPrice, 4)} ${esc(res.currency)}/${esc(res.unit)}
              </div>
              <div style="font-size:12px; color:var(--ink-secondary); display:flex; flex-direction:column; gap:7px;">
                <div><strong>Range:</strong> ${fmtNum(sc.expectedMin, 4)} – ${fmtNum(sc.expectedMax, 4)}</div>
                <div><strong>Impact:</strong> ${esc(sc.marketImpact)}</div>
                <div><strong>Benefit:</strong> ${esc(sc.potentialBenefit)}</div>
                <div><strong>Risk:</strong> ${esc(sc.potentialRisk)}</div>
                <div><strong>Invalidation:</strong> ${esc(sc.invalidationConditions)}</div>
              </div>
            </div>
          `
            )
            .join("")}
        </div>

        <div class="skeuo-card">
          <div class="section-heading"><span>Walk-Forward Model Comparison (Sorted by RMSE)</span></div>
          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr><th>Model</th><th>Eligible</th><th>MAE</th><th>RMSE</th><th>MAPE (%)</th><th>Notes</th></tr>
              </thead>
              <tbody>
                ${(res.candidateModels || [])
                  .map(
                    (m) => `
                  <tr>
                    <td><strong>${esc(m.modelName)}</strong>${m.modelName === res.selectedModel ? ' <span class="tag tag-emerald">Winner</span>' : ""}</td>
                    <td>${m.eligible ? '<span class="tag tag-emerald">Yes</span>' : '<span class="tag">Skipped</span>'}</td>
                    <td class="mono">${m.eligible ? fmtNum(m.mae, 4) : "—"}</td>
                    <td class="mono">${m.eligible ? fmtNum(m.rmse, 4) : "—"}</td>
                    <td class="mono">${m.eligible ? `${fmtNum(m.mape, 2)}%` : "—"}</td>
                    <td>${esc(m.reason)}</td>
                  </tr>
                `
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>
      `
          : ""
      }
    `;

    if (res.sufficientData) {
      charts.renderPlotlyFigure("fc-plotly-chart", res.plotlyFigure, "Forecast unavailable");
    }

    document.getElementById("fc-run").addEventListener("click", () => {
      state.forecastParams.product = document.getElementById("fc-prod").value;
      state.forecastParams.priceType = document.getElementById("fc-pt").value;
      state.forecastParams.horizonDays = Number(document.getElementById("fc-horizon").value) || 30;
      renderCurrentPage();
    });
  }

  // --- PAGE 5: TRADER PROFILE ---
  async function renderTraderProfile(main) {
    if (state.activeCompanyId > 0 && !state.traderModeNew) {
      state.companyDetail = await api.getCompany(state.activeCompanyId);
    } else {
      state.companyDetail = null;
    }

    const tabs = [
      { id: "company", label: "Company & Financials" },
      { id: "inventory", label: "Inventory Lots" },
      { id: "suppliers", label: "Suppliers" },
      { id: "buyers", label: "Buyers" },
      { id: "contracts", label: "Contracts" },
      { id: "costs", label: "Operational Costs" },
      { id: "import", label: "CSV / Excel Import" },
    ];

    main.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">${esc(t(state.lang, "nav_trader"))}</h1>
          <p class="page-subtitle">Manage physical company capital, stock lots, counterparty bids, contracts, landed costs, and batch spreadsheet imports.</p>
        </div>
        <div class="page-actions">
          <button type="button" class="skeuo-btn-bronze" id="tp-new-company">+ New Company Profile</button>
        </div>
      </div>

      <div class="tab-bar">
        ${tabs
          .map(
            (tb) => `<button type="button" class="tab-btn${state.traderTab === tb.id ? " active" : ""}" data-tp-tab="${tb.id}">${esc(tb.label)}</button>`
          )
          .join("")}
      </div>

      <div id="tp-tab-body"></div>
    `;

    document.getElementById("tp-new-company").addEventListener("click", () => {
      state.traderModeNew = true;
      state.traderTab = "company";
      renderCurrentPage();
    });

    main.querySelectorAll("[data-tp-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.traderTab = btn.getAttribute("data-tp-tab");
        if (state.traderTab !== "company") state.traderModeNew = false;
        renderCurrentPage();
      });
    });

    const body = document.getElementById("tp-tab-body");
    if (state.traderTab === "company") renderTraderCompanyTab(body);
    else if (state.traderTab === "import") renderTraderImportTab(body);
    else if (!state.activeCompanyId || !state.companyDetail) {
      body.innerHTML = `<div class="notice-banner"><span>Create or select a company profile first before adding inventory, suppliers, buyers, contracts, or operational costs.</span></div>`;
    } else if (state.traderTab === "inventory") renderTraderInventoryTab(body);
    else if (state.traderTab === "suppliers") renderTraderSuppliersTab(body);
    else if (state.traderTab === "buyers") renderTraderBuyersTab(body);
    else if (state.traderTab === "contracts") renderTraderContractsTab(body);
    else if (state.traderTab === "costs") renderTraderCostsTab(body);
  }

  function renderTraderCompanyTab(body) {
    const d = !state.traderModeNew ? state.companyDetail : null;
    const c = (d && d.company) || {};
    const f = (d && d.financials) || {};
    const markets = c.operating_markets || ["EUROPE", "USA"];

    body.innerHTML = `
      <form id="tp-company-form" class="skeuo-card list-stack">
        <div class="section-heading">
          <span>${d ? `Edit Company: ${esc(c.name)}` : "Create New Physical Fuel Company"}</span>
          ${d ? `<span class="tag tag-emerald">ID #${c.id}</span>` : ""}
        </div>
        <div class="form-grid">
          <div class="field-group">
            <label class="field-label">Company Name *</label>
            <input class="skeuo-input" name="name" required value="${esc(c.name || "")}" placeholder="Atlas Energy Trading SA" />
          </div>
          <div class="field-group">
            <label class="field-label">Country *</label>
            <input class="skeuo-input" name="country" required value="${esc(c.country || "")}" placeholder="Morocco / France / USA" />
          </div>
          <div class="field-group">
            <label class="field-label">Business Type</label>
            <select class="skeuo-select" name="business_type">
              ${["Wholesale Trader", "Importer / Distributor", "Bunkering & Marine", "Fleet / Retail Operator"]
                .map((bt) => `<option value="${esc(bt)}"${c.business_type === bt ? " selected" : ""}>${esc(bt)}</option>`)
                .join("")}
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">Preferred Currency</label>
            <select class="skeuo-select" name="preferred_currency">
              ${["USD", "EUR", "MAD", "GBP", "NGN", "ZAR"].map((cur) => `<option value="${cur}"${(c.preferred_currency || "USD") === cur ? " selected" : ""}>${cur}</option>`).join("")}
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">Preferred Unit</label>
            <select class="skeuo-select" name="preferred_unit">
              ${["L", "gal", "MT"].map((u) => `<option value="${u}"${(c.preferred_unit || "L") === u ? " selected" : ""}>${u}</option>`).join("")}
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">Operating Markets</label>
            <div style="display:flex; gap:10px; padding-top:6px;">
              ${["EUROPE", "USA", "AFRICA"]
                .map(
                  (mk) => `<label style="font-size:12.5px; display:flex; align-items:center; gap:4px;"><input type="checkbox" name="operating_markets" value="${mk}"${markets.includes(mk) ? " checked" : ""} /> ${mk}</label>`
                )
                .join("")}
            </div>
          </div>
        </div>

        <hr style="border:none; border-top:1px solid var(--border-hairline); width:100%;" />
        <div class="section-heading" style="margin-bottom:4px;"><span>Financial Reserves & Risk Parameters</span></div>

        <div class="form-grid">
          <div class="field-group">
            <label class="field-label">Total Capital</label>
            <input class="skeuo-input mono" type="number" step="0.01" name="total_capital" value="${f.total_capital ?? 0}" />
          </div>
          <div class="field-group">
            <label class="field-label">Available Cash</label>
            <input class="skeuo-input mono" type="number" step="0.01" name="available_cash" value="${f.available_cash ?? 0}" />
          </div>
          <div class="field-group">
            <label class="field-label">Committed Capital</label>
            <input class="skeuo-input mono" type="number" step="0.01" name="committed_capital" value="${f.committed_capital ?? 0}" />
          </div>
          <div class="field-group">
            <label class="field-label">Max Single Investment</label>
            <input class="skeuo-input mono" type="number" step="0.01" name="max_investment" value="${f.max_investment ?? 0}" />
          </div>
          <div class="field-group">
            <label class="field-label">Financing Cost (Annual %)</label>
            <input class="skeuo-input mono" type="number" step="0.01" name="financing_cost_pct" value="${f.financing_cost_pct ?? 6.5}" />
          </div>
          <div class="field-group">
            <label class="field-label">Target Net Margin (%)</label>
            <input class="skeuo-input mono" type="number" step="0.1" name="target_margin_pct" value="${f.target_margin_pct ?? 5.0}" />
          </div>
          <div class="field-group">
            <label class="field-label">Max Acceptable Loss</label>
            <input class="skeuo-input mono" type="number" step="0.01" name="max_acceptable_loss" value="${f.max_acceptable_loss ?? 0}" />
          </div>
          <div class="field-group">
            <label class="field-label">Risk Tolerance</label>
            <select class="skeuo-select" name="risk_tolerance">
              ${["conservative", "moderate", "aggressive"].map((rt) => `<option value="${rt}"${(f.risk_tolerance || "moderate") === rt ? " selected" : ""}>${rt}</option>`).join("")}
            </select>
          </div>
        </div>

        <div style="display:flex; gap:10px;">
          <button type="submit" class="skeuo-btn-bronze">${d ? esc(t(state.lang, "saveChanges")) : "Create Company Profile"}</button>
          ${d ? "" : `<button type="button" class="skeuo-btn-secondary" id="tp-cancel-new">${esc(t(state.lang, "cancel"))}</button>`}
        </div>
      </form>
    `;

    const cancelBtn = document.getElementById("tp-cancel-new");
    if (cancelBtn) {
      cancelBtn.addEventListener("click", () => {
        state.traderModeNew = false;
        renderCurrentPage();
      });
    }

    document.getElementById("tp-company-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const opMarkets = fd.getAll("operating_markets");
      const payload = {
        name: fd.get("name"),
        country: fd.get("country"),
        business_type: fd.get("business_type"),
        preferred_currency: fd.get("preferred_currency"),
        preferred_unit: fd.get("preferred_unit"),
        operating_markets: opMarkets.length ? opMarkets : ["USA", "EUROPE"],
        financials: {
          total_capital: Number(fd.get("total_capital") || 0),
          available_cash: Number(fd.get("available_cash") || 0),
          committed_capital: Number(fd.get("committed_capital") || 0),
          max_investment: Number(fd.get("max_investment") || 0),
          financing_cost_pct: Number(fd.get("financing_cost_pct") || 0),
          target_margin_pct: Number(fd.get("target_margin_pct") || 5),
          max_acceptable_loss: Number(fd.get("max_acceptable_loss") || 0),
          risk_tolerance: fd.get("risk_tolerance"),
        },
      };
      try {
        if (d && d.company && d.company.id) {
          await api.updateCompany(d.company.id, payload);
          toast("Company profile updated.");
        } else {
          const created = await api.createCompany(payload);
          state.activeCompanyId = created.id;
          state.traderModeNew = false;
          toast("Company profile created.");
        }
        await refreshBootstrap(true);
        await renderCurrentPage();
      } catch (err) {
        toast(err.message, true);
      }
    });
  }

  function renderTraderInventoryTab(body) {
    const items = state.companyDetail.inventory || [];
    body.innerHTML = `
      <div class="list-stack">
        <form id="tp-inv-form" class="skeuo-card">
          <div class="section-heading"><span>Add Physical Inventory Lot</span></div>
          <div class="form-grid">
            <div class="field-group"><label class="field-label">Product</label><select name="product_code" class="skeuo-select"><option value="diesel">Diesel</option><option value="gasoline">Gasoline</option></select></div>
            <div class="field-group"><label class="field-label">Quantity *</label><input name="quantity" type="number" step="0.01" required class="skeuo-input mono" placeholder="50000" /></div>
            <div class="field-group"><label class="field-label">Unit</label><select name="unit" class="skeuo-select"><option value="L">L</option><option value="gal">gal</option><option value="MT">MT</option></select></div>
            <div class="field-group"><label class="field-label">Purchase Price *</label><input name="purchase_price" type="number" step="0.0001" required class="skeuo-input mono" placeholder="1.08" /></div>
            <div class="field-group"><label class="field-label">Currency</label><select name="currency" class="skeuo-select"><option value="USD">USD</option><option value="EUR">EUR</option><option value="MAD">MAD</option><option value="GBP">GBP</option></select></div>
            <div class="field-group"><label class="field-label">Storage Location *</label><input name="storage_location" required class="skeuo-input" placeholder="Tangier Med Terminal" /></div>
            <div class="field-group"><label class="field-label">Storage Cost / Unit / Month</label><input name="storage_cost_per_unit_month" type="number" step="0.0001" class="skeuo-input mono" value="0" /></div>
            <div class="field-group"><label class="field-label">Expected Selling Price</label><input name="expected_selling_price" type="number" step="0.0001" class="skeuo-input mono" placeholder="Optional" /></div>
          </div>
          <button type="submit" class="skeuo-btn-bronze" style="margin-top:12px;">Add Inventory Lot</button>
        </form>

        <div class="skeuo-card">
          <div class="section-heading"><span>Recorded Inventory Lots (${items.length})</span></div>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Product</th><th>Qty</th><th>Purchase Price</th><th>Storage</th><th>Expected Sell</th><th>Status</th><th></th></tr></thead>
              <tbody>
                ${
                  items.length === 0
                    ? `<tr><td colspan="7" class="empty-state">No inventory lots recorded.</td></tr>`
                    : items
                        .map(
                          (x) => `
                    <tr>
                      <td><strong>${esc(x.product_code.toUpperCase())}</strong></td>
                      <td class="mono">${fmtNum(x.quantity, 0)} ${esc(x.unit)}</td>
                      <td class="mono">${fmtNum(x.purchase_price, 4)} ${esc(x.currency)}/${esc(x.unit)}</td>
                      <td>${esc(x.storage_location)}</td>
                      <td class="mono">${x.expected_selling_price ? `${fmtNum(x.expected_selling_price, 4)} ${esc(x.currency)}` : "—"}</td>
                      <td><span class="tag">${esc(x.availability_status)}</span></td>
                      <td><button type="button" class="skeuo-btn-danger" data-del-inv="${x.id}">${esc(t(state.lang, "delete"))}</button></td>
                    </tr>
                  `
                        )
                        .join("")
                }
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    document.getElementById("tp-inv-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await api.addInventory(state.activeCompanyId, {
          product_code: fd.get("product_code"),
          quantity: Number(fd.get("quantity")),
          unit: fd.get("unit"),
          purchase_price: Number(fd.get("purchase_price")),
          currency: fd.get("currency"),
          storage_location: fd.get("storage_location"),
          storage_cost_per_unit_month: Number(fd.get("storage_cost_per_unit_month") || 0),
          expected_selling_price: fd.get("expected_selling_price") ? Number(fd.get("expected_selling_price")) : null,
        });
        toast("Inventory lot added.");
        await refreshBootstrap(true);
        await renderCurrentPage();
      } catch (err) {
        toast(err.message, true);
      }
    });

    body.querySelectorAll("[data-del-inv]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = Number(btn.getAttribute("data-del-inv"));
        openModal("Delete Inventory Lot", "Are you sure you want to remove this inventory lot?", t(state.lang, "delete"), async () => {
          await api.deleteInventory(state.activeCompanyId, id);
          toast("Inventory lot removed.");
          await renderCurrentPage();
        });
      });
    });
  }

  function renderTraderSuppliersTab(body) {
    const items = state.companyDetail.suppliers || [];
    body.innerHTML = `
      <div class="list-stack">
        <form id="tp-sup-form" class="skeuo-card">
          <div class="section-heading"><span>Add Supplier Offer</span></div>
          <div class="form-grid">
            <div class="field-group"><label class="field-label">Supplier Name *</label><input name="name" required class="skeuo-input" placeholder="Mediterranean Supply Co" /></div>
            <div class="field-group"><label class="field-label">Country *</label><input name="country" required class="skeuo-input" placeholder="Spain" /></div>
            <div class="field-group"><label class="field-label">Product</label><select name="product_code" class="skeuo-select"><option value="diesel">Diesel</option><option value="gasoline">Gasoline</option></select></div>
            <div class="field-group"><label class="field-label">Available Quantity *</label><input name="available_quantity" type="number" step="0.01" required class="skeuo-input mono" placeholder="100000" /></div>
            <div class="field-group"><label class="field-label">Unit</label><select name="unit" class="skeuo-select"><option value="L">L</option><option value="gal">gal</option><option value="MT">MT</option></select></div>
            <div class="field-group"><label class="field-label">Offer Price *</label><input name="offer_price" type="number" step="0.0001" required class="skeuo-input mono" placeholder="1.04" /></div>
            <div class="field-group"><label class="field-label">Currency</label><select name="currency" class="skeuo-select"><option value="USD">USD</option><option value="EUR">EUR</option><option value="MAD">MAD</option></select></div>
            <div class="field-group"><label class="field-label">Delivery Location</label><input name="delivery_location" class="skeuo-input" placeholder="Algeciras FOB" /></div>
            <div class="field-group"><label class="field-label">Offer Validity Date</label><input name="offer_validity" type="date" class="skeuo-input mono" /></div>
          </div>
          <button type="submit" class="skeuo-btn-bronze" style="margin-top:12px;">Add Supplier Offer</button>
        </form>

        <div class="skeuo-card">
          <div class="section-heading"><span>Active Supplier Quotes (${items.length})</span></div>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Supplier</th><th>Country</th><th>Product</th><th>Qty</th><th>Offer Price</th><th>Location</th><th>Validity</th><th></th></tr></thead>
              <tbody>
                ${
                  items.length === 0
                    ? `<tr><td colspan="8" class="empty-state">No supplier offers recorded.</td></tr>`
                    : items
                        .map(
                          (x) => `
                    <tr>
                      <td><strong>${esc(x.name)}</strong></td>
                      <td>${esc(x.country)}</td>
                      <td>${esc(x.product_code.toUpperCase())}</td>
                      <td class="mono">${fmtNum(x.available_quantity, 0)} ${esc(x.unit)}</td>
                      <td class="mono">${fmtNum(x.offer_price, 4)} ${esc(x.currency)}/${esc(x.unit)}</td>
                      <td>${esc(x.delivery_location)}</td>
                      <td class="mono">${esc(x.offer_validity || "—")}</td>
                      <td><button type="button" class="skeuo-btn-danger" data-del-sup="${x.id}">${esc(t(state.lang, "delete"))}</button></td>
                    </tr>
                  `
                        )
                        .join("")
                }
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    document.getElementById("tp-sup-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await api.addSupplier(state.activeCompanyId, {
          name: fd.get("name"),
          country: fd.get("country"),
          product_code: fd.get("product_code"),
          available_quantity: Number(fd.get("available_quantity")),
          unit: fd.get("unit"),
          offer_price: Number(fd.get("offer_price")),
          currency: fd.get("currency"),
          delivery_location: fd.get("delivery_location"),
          offer_validity: fd.get("offer_validity") || null,
        });
        toast("Supplier offer added.");
        await refreshBootstrap(true);
        await renderCurrentPage();
      } catch (err) {
        toast(err.message, true);
      }
    });

    body.querySelectorAll("[data-del-sup]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = Number(btn.getAttribute("data-del-sup"));
        openModal("Delete Supplier Offer", "Remove this supplier quote?", t(state.lang, "delete"), async () => {
          await api.deleteSupplier(state.activeCompanyId, id);
          toast("Supplier offer removed.");
          await renderCurrentPage();
        });
      });
    });
  }

  function renderTraderBuyersTab(body) {
    const items = state.companyDetail.buyers || [];
    body.innerHTML = `
      <div class="list-stack">
        <form id="tp-buy-form" class="skeuo-card">
          <div class="section-heading"><span>Add Buyer Bid</span></div>
          <div class="form-grid">
            <div class="field-group"><label class="field-label">Buyer Name *</label><input name="name" required class="skeuo-input" placeholder="Regional Fleet Distribution" /></div>
            <div class="field-group"><label class="field-label">Country *</label><input name="country" required class="skeuo-input" placeholder="Morocco" /></div>
            <div class="field-group"><label class="field-label">Product</label><select name="product_code" class="skeuo-select"><option value="diesel">Diesel</option><option value="gasoline">Gasoline</option></select></div>
            <div class="field-group"><label class="field-label">Required Quantity *</label><input name="required_quantity" type="number" step="0.01" required class="skeuo-input mono" placeholder="60000" /></div>
            <div class="field-group"><label class="field-label">Unit</label><select name="unit" class="skeuo-select"><option value="L">L</option><option value="gal">gal</option><option value="MT">MT</option></select></div>
            <div class="field-group"><label class="field-label">Offered Price *</label><input name="offered_price" type="number" step="0.0001" required class="skeuo-input mono" placeholder="1.24" /></div>
            <div class="field-group"><label class="field-label">Currency</label><select name="currency" class="skeuo-select"><option value="USD">USD</option><option value="EUR">EUR</option><option value="MAD">MAD</option></select></div>
            <div class="field-group"><label class="field-label">Delivery Location</label><input name="delivery_location" class="skeuo-input" placeholder="Casablanca Depot" /></div>
            <div class="field-group"><label class="field-label">Offer Validity Date</label><input name="offer_validity" type="date" class="skeuo-input mono" /></div>
          </div>
          <button type="submit" class="skeuo-btn-bronze" style="margin-top:12px;">Add Buyer Bid</button>
        </form>

        <div class="skeuo-card">
          <div class="section-heading"><span>Active Buyer Bids (${items.length})</span></div>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Buyer</th><th>Country</th><th>Product</th><th>Qty</th><th>Offered Price</th><th>Location</th><th>Validity</th><th></th></tr></thead>
              <tbody>
                ${
                  items.length === 0
                    ? `<tr><td colspan="8" class="empty-state">No buyer bids recorded.</td></tr>`
                    : items
                        .map(
                          (x) => `
                    <tr>
                      <td><strong>${esc(x.name)}</strong></td>
                      <td>${esc(x.country)}</td>
                      <td>${esc(x.product_code.toUpperCase())}</td>
                      <td class="mono">${fmtNum(x.required_quantity, 0)} ${esc(x.unit)}</td>
                      <td class="mono">${fmtNum(x.offered_price, 4)} ${esc(x.currency)}/${esc(x.unit)}</td>
                      <td>${esc(x.delivery_location)}</td>
                      <td class="mono">${esc(x.offer_validity || "—")}</td>
                      <td><button type="button" class="skeuo-btn-danger" data-del-buy="${x.id}">${esc(t(state.lang, "delete"))}</button></td>
                    </tr>
                  `
                        )
                        .join("")
                }
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    document.getElementById("tp-buy-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await api.addBuyer(state.activeCompanyId, {
          name: fd.get("name"),
          country: fd.get("country"),
          product_code: fd.get("product_code"),
          required_quantity: Number(fd.get("required_quantity")),
          unit: fd.get("unit"),
          offered_price: Number(fd.get("offered_price")),
          currency: fd.get("currency"),
          delivery_location: fd.get("delivery_location"),
          offer_validity: fd.get("offer_validity") || null,
        });
        toast("Buyer bid added.");
        await refreshBootstrap(true);
        await renderCurrentPage();
      } catch (err) {
        toast(err.message, true);
      }
    });

    body.querySelectorAll("[data-del-buy]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = Number(btn.getAttribute("data-del-buy"));
        openModal("Delete Buyer Bid", "Remove this buyer bid?", t(state.lang, "delete"), async () => {
          await api.deleteBuyer(state.activeCompanyId, id);
          toast("Buyer bid removed.");
          await renderCurrentPage();
        });
      });
    });
  }

  function renderTraderContractsTab(body) {
    const items = state.companyDetail.contracts || [];
    body.innerHTML = `
      <div class="list-stack">
        <form id="tp-con-form" class="skeuo-card">
          <div class="section-heading"><span>Add Contract</span></div>
          <div class="form-grid">
            <div class="field-group"><label class="field-label">Type</label><select name="contract_type" class="skeuo-select"><option value="purchase">Purchase</option><option value="sale">Sale</option></select></div>
            <div class="field-group"><label class="field-label">Counterparty *</label><input name="counterparty_name" required class="skeuo-input" placeholder="Atlas Logistics" /></div>
            <div class="field-group"><label class="field-label">Product</label><select name="product_code" class="skeuo-select"><option value="diesel">Diesel</option><option value="gasoline">Gasoline</option></select></div>
            <div class="field-group"><label class="field-label">Quantity *</label><input name="quantity" type="number" step="0.01" required class="skeuo-input mono" placeholder="40000" /></div>
            <div class="field-group"><label class="field-label">Unit</label><select name="unit" class="skeuo-select"><option value="L">L</option><option value="gal">gal</option><option value="MT">MT</option></select></div>
            <div class="field-group"><label class="field-label">Contract Price *</label><input name="contract_price" type="number" step="0.0001" required class="skeuo-input mono" placeholder="1.21" /></div>
            <div class="field-group"><label class="field-label">Currency</label><select name="currency" class="skeuo-select"><option value="USD">USD</option><option value="EUR">EUR</option><option value="MAD">MAD</option></select></div>
            <div class="field-group"><label class="field-label">Delivery Deadline</label><input name="delivery_deadline" type="date" class="skeuo-input mono" /></div>
          </div>
          <button type="submit" class="skeuo-btn-bronze" style="margin-top:12px;">Add Contract</button>
        </form>

        <div class="skeuo-card">
          <div class="section-heading"><span>Contracts (${items.length})</span></div>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Type</th><th>Counterparty</th><th>Product</th><th>Qty</th><th>Price</th><th>Deadline</th><th>Status</th><th></th></tr></thead>
              <tbody>
                ${
                  items.length === 0
                    ? `<tr><td colspan="8" class="empty-state">No contracts recorded.</td></tr>`
                    : items
                        .map(
                          (x) => `
                    <tr>
                      <td><span class="tag ${x.contract_type === "sale" ? "tag-emerald" : "tag-slate"}">${esc(x.contract_type)}</span></td>
                      <td><strong>${esc(x.counterparty_name)}</strong></td>
                      <td>${esc(x.product_code.toUpperCase())}</td>
                      <td class="mono">${fmtNum(x.quantity, 0)} ${esc(x.unit)}</td>
                      <td class="mono">${fmtNum(x.contract_price, 4)} ${esc(x.currency)}/${esc(x.unit)}</td>
                      <td class="mono">${esc(x.delivery_deadline || "—")}</td>
                      <td><span class="tag">${esc(x.status)}</span></td>
                      <td><button type="button" class="skeuo-btn-danger" data-del-con="${x.id}">${esc(t(state.lang, "delete"))}</button></td>
                    </tr>
                  `
                        )
                        .join("")
                }
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    document.getElementById("tp-con-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await api.addContract(state.activeCompanyId, {
          contract_type: fd.get("contract_type"),
          counterparty_name: fd.get("counterparty_name"),
          product_code: fd.get("product_code"),
          quantity: Number(fd.get("quantity")),
          unit: fd.get("unit"),
          contract_price: Number(fd.get("contract_price")),
          currency: fd.get("currency"),
          delivery_deadline: fd.get("delivery_deadline") || null,
        });
        toast("Contract added.");
        await refreshBootstrap(true);
        await renderCurrentPage();
      } catch (err) {
        toast(err.message, true);
      }
    });

    body.querySelectorAll("[data-del-con]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = Number(btn.getAttribute("data-del-con"));
        openModal("Delete Contract", "Remove this contract record?", t(state.lang, "delete"), async () => {
          await api.deleteContract(state.activeCompanyId, id);
          toast("Contract removed.");
          await renderCurrentPage();
        });
      });
    });
  }

  function renderTraderCostsTab(body) {
    const existing = (state.companyDetail.operationalCosts || []).find((o) => o.product_code === state.opCostProduct) || {};
    body.innerHTML = `
      <form id="tp-costs-form" class="skeuo-card list-stack">
        <div class="section-heading">
          <span>Operational & Landed Cost Structure (Per Unit)</span>
          <select id="tp-cost-prod" class="skeuo-select-compact">
            <option value="diesel"${state.opCostProduct === "diesel" ? " selected" : ""}>Diesel</option>
            <option value="gasoline"${state.opCostProduct === "gasoline" ? " selected" : ""}>Gasoline</option>
          </select>
        </div>
        <div class="form-grid">
          <div class="field-group"><label class="field-label">Currency</label><select name="currency" class="skeuo-select">${["USD", "EUR", "MAD", "GBP"].map((c) => `<option value="${c}"${(existing.currency || "USD") === c ? " selected" : ""}>${c}</option>`).join("")}</select></div>
          <div class="field-group"><label class="field-label">Unit</label><select name="unit" class="skeuo-select">${["L", "gal", "MT"].map((u) => `<option value="${u}"${(existing.unit || "L") === u ? " selected" : ""}>${u}</option>`).join("")}</select></div>
          <div class="field-group"><label class="field-label">Transportation</label><input name="transportation" type="number" step="0.0001" class="skeuo-input mono" value="${existing.transportation ?? 0}" /></div>
          <div class="field-group"><label class="field-label">Insurance</label><input name="insurance" type="number" step="0.0001" class="skeuo-input mono" value="${existing.insurance ?? 0}" /></div>
          <div class="field-group"><label class="field-label">Storage</label><input name="storage" type="number" step="0.0001" class="skeuo-input mono" value="${existing.storage ?? 0}" /></div>
          <div class="field-group"><label class="field-label">Customs Duties</label><input name="customs_duties" type="number" step="0.0001" class="skeuo-input mono" value="${existing.customs_duties ?? 0}" /></div>
          <div class="field-group"><label class="field-label">Taxes</label><input name="taxes" type="number" step="0.0001" class="skeuo-input mono" value="${existing.taxes ?? 0}" /></div>
          <div class="field-group"><label class="field-label">Financing</label><input name="financing" type="number" step="0.0001" class="skeuo-input mono" value="${existing.financing ?? 0}" /></div>
          <div class="field-group"><label class="field-label">Loading / Unloading</label><input name="loading_unloading" type="number" step="0.0001" class="skeuo-input mono" value="${existing.loading_unloading ?? 0}" /></div>
          <div class="field-group"><label class="field-label">Other Costs</label><input name="other_costs" type="number" step="0.0001" class="skeuo-input mono" value="${existing.other_costs ?? 0}" /></div>
        </div>
        <div><button type="submit" class="skeuo-btn-bronze">${esc(t(state.lang, "saveChanges"))}</button></div>
      </form>
    `;

    document.getElementById("tp-cost-prod").addEventListener("change", (e) => {
      state.opCostProduct = e.target.value;
      renderTraderCostsTab(body);
    });

    document.getElementById("tp-costs-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await api.upsertOpCosts(state.activeCompanyId, {
          product_code: state.opCostProduct,
          currency: fd.get("currency"),
          unit: fd.get("unit"),
          transportation: Number(fd.get("transportation") || 0),
          insurance: Number(fd.get("insurance") || 0),
          storage: Number(fd.get("storage") || 0),
          customs_duties: Number(fd.get("customs_duties") || 0),
          taxes: Number(fd.get("taxes") || 0),
          financing: Number(fd.get("financing") || 0),
          loading_unloading: Number(fd.get("loading_unloading") || 0),
          other_costs: Number(fd.get("other_costs") || 0),
        });
        toast("Operational costs saved.");
        await renderCurrentPage();
      } catch (err) {
        toast(err.message, true);
      }
    });
  }

  function renderTraderImportTab(body) {
    const pv = state.importPreview;
    const history = (state.companyDetail && state.companyDetail.importHistory) || [];
    const tables = [
      { id: "market_prices", label: "Market Prices (Africa / Regional CSV or Excel)" },
      { id: "inventory_lots", label: "Inventory Lots" },
      { id: "suppliers", label: "Supplier Offers" },
      { id: "buyers", label: "Buyer Bids" },
      { id: "contracts", label: "Contracts" },
    ];

    body.innerHTML = `
      <div class="list-stack">
        <div class="skeuo-card list-stack">
          <div class="section-heading"><span>Import CSV / Excel Data</span></div>
          <div class="filter-bar">
            <div class="field-group" style="min-width:240px;">
              <label class="field-label">Target Table</label>
              <select id="imp-table" class="skeuo-select">
                ${tables.map((tb) => `<option value="${tb.id}"${state.importTargetTable === tb.id ? " selected" : ""}>${esc(tb.label)}</option>`).join("")}
              </select>
            </div>
            <div class="field-group" style="min-width:240px;">
              <label class="field-label">Select .csv or .xlsx File</label>
              <input id="imp-file" type="file" accept=".csv,.xlsx,.xls" class="skeuo-input" />
            </div>
            <button type="button" class="skeuo-btn-bronze" id="imp-preview-btn">Validate & Preview</button>
            <a class="skeuo-btn-secondary" id="imp-template-link" href="/api/import/template/${esc(state.importTargetTable)}">Download CSV Template</a>
          </div>
        </div>

        ${
          pv
            ? `
          <div class="skeuo-card list-stack">
            <div class="section-heading">
              <span>Validation Preview: ${esc(state.importFilename)}</span>
              <div>
                <span class="tag tag-emerald">${pv.validRows.length} Valid</span>
                <span class="tag tag-crimson">${pv.errors.length} Errors</span>
                <span class="tag tag-amber">${pv.warnings.length} Warnings</span>
              </div>
            </div>
            ${
              pv.errors.length
                ? `<div class="table-wrap"><table class="data-table"><thead><tr><th>Row</th><th>Field</th><th>Error</th></tr></thead><tbody>${pv.errors
                    .map((er) => `<tr><td class="mono">${er.row}</td><td>${esc(er.field)}</td><td>${esc(er.message)}</td></tr>`)
                    .join("")}</tbody></table></div>`
                : ""
            }
            ${
              pv.validRows.length
                ? `<div><button type="button" class="skeuo-btn-bronze" id="imp-commit-btn">Commit ${pv.validRows.length} Valid Rows to SQLite</button></div>`
                : ""
            }
          </div>
        `
            : ""
        }

        <div class="skeuo-card">
          <div class="section-heading"><span>Recent Import History (${history.length})</span></div>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Filename</th><th>Table</th><th>Imported</th><th>Errors</th><th>Status</th><th>Date</th></tr></thead>
              <tbody>
                ${
                  history.length === 0
                    ? `<tr><td colspan="6" class="empty-state">No spreadsheet imports recorded for this company yet.</td></tr>`
                    : history
                        .map(
                          (h) => `
                    <tr>
                      <td>${esc(h.filename)}</td>
                      <td class="mono">${esc(h.target_table)}</td>
                      <td class="mono">${h.imported_rows}</td>
                      <td class="mono">${h.error_rows}</td>
                      <td><span class="tag">${esc(h.status)}</span></td>
                      <td class="mono">${esc(h.created_at.slice(0, 19).replace("T", " "))}</td>
                    </tr>
                  `
                        )
                        .join("")
                }
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    document.getElementById("imp-table").addEventListener("change", (e) => {
      state.importTargetTable = e.target.value;
      document.getElementById("imp-template-link").href = `/api/import/template/${encodeURIComponent(state.importTargetTable)}`;
    });

    document.getElementById("imp-preview-btn").addEventListener("click", async () => {
      const fileEl = document.getElementById("imp-file");
      if (!fileEl.files || !fileEl.files[0]) {
        toast("Please select a .csv or .xlsx file first.", true);
        return;
      }
      const file = fileEl.files[0];
      try {
        state.importTargetTable = document.getElementById("imp-table").value;
        state.importFilename = file.name;
        state.importPreview = await api.previewImport(file, state.importTargetTable);
        renderTraderImportTab(body);
      } catch (err) {
        toast(err.message, true);
      }
    });

    const commitBtn = document.getElementById("imp-commit-btn");
    if (commitBtn) {
      commitBtn.addEventListener("click", async () => {
        try {
          const res = await api.commitImport({
            filename: state.importFilename,
            targetTable: state.importTargetTable,
            validRows: state.importPreview.validRows,
            companyId: state.activeCompanyId,
            errorCount: state.importPreview.errors.length,
          });
          toast(`Committed ${res.inserted} rows to SQLite.`);
          state.importPreview = null;
          await refreshBootstrap(true);
          await renderCurrentPage();
        } catch (err) {
          toast(err.message, true);
        }
      });
    }
  }

  // --- PAGE 6: FINANCIAL ANALYSIS ---
  async function renderFinancialAnalysis(main) {
    if (!state.activeCompanyId) {
      main.innerHTML = `<div class="page-header"><h1 class="page-title">${esc(t(state.lang, "nav_financial"))}</h1></div><div class="skeuo-card"><p>${esc(t(state.lang, "createProfilePrompt"))}</p><button class="skeuo-btn-bronze" id="fa-go-tp">${esc(t(state.lang, "openTraderProfile"))}</button></div>`;
      document.getElementById("fa-go-tp").addEventListener("click", () => navigate("trader"));
      return;
    }

    const res = await api.getFinancialAnalysis(state.activeCompanyId, state.market, state.country);
    const f = res.financial;

    main.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">${esc(t(state.lang, "nav_financial"))}</h1>
          <p class="page-subtitle">Landed cost breakdown, inventory break-even thresholds, and liquidity exposure in ${esc(f.currency)}/${esc(f.unit)}.</p>
        </div>
        <div class="page-actions">${exportBarHtml()}</div>
      </div>

      <div class="grid-kpi">
        <div class="skeuo-card kpi-card">
          <span class="kpi-label">Available Cash / Free Liquidity</span>
          <span class="kpi-value">${fmtNum(f.availableLiquidity, 2)} ${esc(f.currency)}</span>
          <span class="kpi-meta">Cash: ${fmtNum(f.availableCash, 2)} · Committed: ${fmtNum(f.committedCapital, 2)}</span>
        </div>
        <div class="skeuo-card kpi-card">
          <span class="kpi-label">Total Acquisition Cost</span>
          <span class="kpi-value">${fmtNum(f.totalAcquisitionCost, 2)} ${esc(f.currency)}</span>
          <span class="kpi-meta">Purchase: ${fmtNum(f.totalPurchaseCost, 2)} + Ops: ${fmtNum(f.totalOperationalLandedCost, 2)}</span>
        </div>
        <div class="skeuo-card kpi-card">
          <span class="kpi-label">Estimated Revenue</span>
          <span class="kpi-value">${fmtNum(f.estimatedSellingRevenue, 2)} ${esc(f.currency)}</span>
          <span class="kpi-meta">Volume: ${fmtNum(f.totalInventoryQuantity, 0)} ${esc(f.unit)}</span>
        </div>
        <div class="skeuo-card kpi-card">
          <span class="kpi-label">Estimated Net Profit</span>
          <span class="kpi-value" style="color:${f.netProfit >= 0 ? "var(--semantic-emerald)" : "var(--semantic-crimson)"};">${fmtNum(f.netProfit, 2)} ${esc(f.currency)}</span>
          <span class="kpi-meta">Net Margin: ${fmtNum(f.profitMarginPct, 2)}%</span>
        </div>
      </div>

      <div class="grid-2">
        <div class="skeuo-card">
          <div id="fa-cost-chart" class="chart-box"></div>
        </div>
        <div class="skeuo-card">
          <div class="section-heading"><span>Cost Component Breakdown</span></div>
          <div class="list-stack" style="font-size:12.5px;">
            <div class="row-item"><span>Purchase Cost</span><strong class="mono">${fmtNum(f.totalPurchaseCost, 2)} ${esc(f.currency)}</strong></div>
            <div class="row-item"><span>Transportation</span><strong class="mono">${fmtNum(f.transportationCost, 2)} ${esc(f.currency)}</strong></div>
            <div class="row-item"><span>Customs & Taxes</span><strong class="mono">${fmtNum(f.taxAndCustomsCost, 2)} ${esc(f.currency)}</strong></div>
            <div class="row-item"><span>Storage</span><strong class="mono">${fmtNum(f.storageCost, 2)} ${esc(f.currency)}</strong></div>
            <div class="row-item"><span>Financing</span><strong class="mono">${fmtNum(f.financingCost, 2)} ${esc(f.currency)}</strong></div>
            <div class="row-item"><span>Insurance & Loading</span><strong class="mono">${fmtNum(f.insuranceCost + f.loadingOtherCost, 2)} ${esc(f.currency)}</strong></div>
          </div>
        </div>
      </div>

      <div class="skeuo-card">
        <div class="section-heading"><span>Break-Even Price by Product</span></div>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Product</th><th>Quantity</th><th>Avg Purchase</th><th>Landed Break-Even</th><th>Reference Exit Bid</th><th>Est. Margin (%)</th></tr></thead>
            <tbody>
              ${
                (f.breakEvenByProduct || []).length === 0
                  ? `<tr><td colspan="6" class="empty-state">Add inventory lots in Trader Profile to compute product break-even prices.</td></tr>`
                  : f.breakEvenByProduct
                      .map(
                        (b) => `
                  <tr>
                    <td><strong>${esc(b.productCode.toUpperCase())}</strong></td>
                    <td class="mono">${fmtNum(b.quantity, 0)} ${esc(f.unit)}</td>
                    <td class="mono">${fmtNum(b.avgPurchasePrice, 4)} ${esc(f.currency)}/${esc(f.unit)}</td>
                    <td class="mono"><strong>${fmtNum(b.breakEvenPrice, 4)} ${esc(f.currency)}/${esc(f.unit)}</strong></td>
                    <td class="mono">${b.referenceSellingPrice !== null ? `${fmtNum(b.referenceSellingPrice, 4)} ${esc(f.currency)}/${esc(f.unit)}` : "—"}</td>
                    <td class="mono" style="color:${b.estimatedMarginPct !== null && b.estimatedMarginPct < 0 ? "var(--semantic-crimson)" : "var(--semantic-emerald)"};">${b.estimatedMarginPct !== null ? `${fmtNum(b.estimatedMarginPct, 2)}%` : "—"}</td>
                  </tr>
                `
                      )
                      .join("")
              }
            </tbody>
          </table>
        </div>
      </div>

      ${
        (f.fxProvenance || []).length
          ? `<div class="skeuo-recessed" style="font-size:12px;"><strong>FX Conversion Provenance:</strong> ${f.fxProvenance
              .map((fx) => `${esc(fx.pair)} = ${fmtNum(fx.rate, 5)} (${esc(fx.date)}, ${esc(fx.source)})`)
              .join(" · ")}</div>`
          : ""
      }
    `;

    charts.renderPlotlyFigure("fa-cost-chart", f.plotlyCostFigure, "No landed cost breakdown yet.");
  }

  // --- PAGE 7: DECISION CENTER & RISK MANAGEMENT ---
  async function renderDecisionCenter(main) {
    if (!state.activeCompanyId) {
      main.innerHTML = `<div class="page-header"><h1 class="page-title">${esc(t(state.lang, "nav_decisions"))}</h1></div><div class="skeuo-card"><p>${esc(t(state.lang, "createProfilePrompt"))}</p><button class="skeuo-btn-bronze" id="dc-go-tp">${esc(t(state.lang, "openTraderProfile"))}</button></div>`;
      document.getElementById("dc-go-tp").addEventListener("click", () => navigate("trader"));
      return;
    }

    const res = await api.getFinancialAnalysis(state.activeCompanyId, state.market, state.country);
    const recs = (res.decisions && res.decisions.recommendations) || [];
    const risks = res.risks || [];
    const cur = (res.financial && res.financial.currency) || state.currency;

    main.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">${esc(t(state.lang, "nav_decisions"))}</h1>
          <p class="page-subtitle">Transparent rule-based trading recommendations and SciPy 95% Value-at-Risk assessment for ${esc(state.market)} · ${esc(state.country)}.</p>
        </div>
        <div class="page-actions">
          <button type="button" class="skeuo-btn-bronze" id="dc-refresh">Re-Evaluate Decisions</button>
          ${exportBarHtml()}
        </div>
      </div>

      <div class="grid-2">
        ${recs
          .map(
            (r) => `
          <div class="skeuo-card list-stack">
            <div class="section-heading">
              <span>${esc(r.productCode.toUpperCase())} · ${esc(r.countryCode)}</span>
              <div style="display:flex; gap:6px;">
                <span class="tag ${actionTagClass(r.action)}">${esc(r.action)}</span>
                <span class="tag">${esc(r.confidenceLevel)} Confidence</span>
              </div>
            </div>
            <div class="grid-3" style="gap:8px;">
              <div class="skeuo-recessed"><div class="kpi-label">Suggested Qty</div><div class="mono" style="font-weight:700;">${fmtNum(r.suggestedQuantity, 0)} ${esc(r.unit)}</div></div>
              <div class="skeuo-recessed"><div class="kpi-label">Est. Cost / Rev</div><div class="mono" style="font-weight:700;">${fmtNum(r.estimatedPurchaseCost, 0)} / ${fmtNum(r.estimatedSellingRevenue, 0)} ${esc(cur)}</div></div>
              <div class="skeuo-recessed"><div class="kpi-label">Est. Net Profit</div><div class="mono" style="font-weight:700; color:${r.estimatedNetProfit >= 0 ? "var(--semantic-emerald)" : "var(--semantic-crimson)"};">${fmtNum(r.estimatedNetProfit, 2)} ${esc(cur)}</div></div>
            </div>
            <div style="font-size:12.5px;"><strong>Execution Window:</strong> ${esc(r.timeWindow)}</div>
            <div style="font-size:12.5px;"><strong>Supporting Reasons:</strong><ul>${(r.reasons || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>
            <div style="font-size:12.5px;"><strong>Key Risks:</strong><ul>${(r.risks || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>
            <div style="font-size:12.5px;"><strong>Invalidation Conditions:</strong><ul>${(r.invalidationConditions || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>
            <div style="font-size:12px; color:var(--ink-secondary);"><strong>Assumptions:</strong> ${(r.assumptions || []).map(esc).join(" · ")}</div>
            <div class="skeuo-recessed" style="font-size:12px;">
              <strong>Alternative Strategies:</strong>
              ${(r.alternatives || [])
                .map((al) => `<div style="margin-top:4px;"><strong>${esc(al.strategy)}</strong> (Est. Net: ${fmtNum(al.expectedNetProfit, 2)} ${esc(cur)}) — ${esc(al.summary)}</div>`)
                .join("")}
            </div>
          </div>
        `
          )
          .join("")}
      </div>

      <div class="skeuo-card">
        <div class="section-heading"><span>Risk Management & 95% Parametric VaR Monitor</span><span class="tag">${risks.length} alerts</span></div>
        ${
          risks.length === 0
            ? `<div class="empty-state">No elevated risks identified under current capital, inventory, and volatility conditions.</div>`
            : `
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Category</th><th>Severity</th><th>Affected Entity</th><th>Metric / 95% VaR</th><th>Explanation</th><th>Mitigation</th></tr></thead>
              <tbody>
                ${risks
                  .map(
                    (rk) => `
                  <tr>
                    <td><strong>${esc(rk.category)}</strong></td>
                    <td><span class="tag ${severityTagClass(rk.severity)}">${esc(rk.severity)}</span></td>
                    <td>${esc(rk.affectedEntity)}</td>
                    <td class="mono">${esc(rk.metricValue)}</td>
                    <td>${esc(rk.explanation)}</td>
                    <td>${esc(rk.mitigation)}</td>
                  </tr>
                `
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        `
        }
      </div>
    `;

    document.getElementById("dc-refresh").addEventListener("click", renderCurrentPage);
  }

  // --- PAGE 8: NOTIFICATION CENTER ---
  async function renderNotifications(main) {
    const nf = state.notifFilters;
    const res = await api.getNotifications({
      category: nf.category,
      severity: nf.severity,
      unreadOnly: nf.unreadOnly,
    });
    const items = res.items || [];

    main.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">${esc(t(state.lang, "nav_notifications"))}</h1>
          <p class="page-subtitle">Deterministic rule-based alerts across market spikes, ML anomalies, liquidity, contract deadlines, and data sources.</p>
        </div>
        <div class="page-actions">
          <button type="button" class="skeuo-btn-secondary" id="nf-eval">${esc(t(state.lang, "evaluateRules"))}</button>
          <button type="button" class="skeuo-btn-bronze" id="nf-mark-all">${esc(t(state.lang, "markAllRead"))}</button>
        </div>
      </div>

      <div class="skeuo-card">
        <div class="filter-bar">
          <div class="field-group">
            <label class="field-label">Category</label>
            <select id="nf-cat" class="skeuo-select">
              ${["all", "price_movement", "volatility", "anomaly", "forecast_shift", "liquidity", "contract_deadline", "data_source", "system_error"]
                .map((c) => `<option value="${c}"${nf.category === c ? " selected" : ""}>${esc(c)}</option>`)
                .join("")}
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">Severity</label>
            <select id="nf-sev" class="skeuo-select">
              ${["all", "critical", "high", "medium", "low"]
                .map((s) => `<option value="${s}"${nf.severity === s ? " selected" : ""}>${esc(s)}</option>`)
                .join("")}
            </select>
          </div>
          <label style="display:flex; align-items:center; gap:6px; font-size:13px; padding-bottom:6px;">
            <input type="checkbox" id="nf-unread"${nf.unreadOnly ? " checked" : ""} /> Unread only
          </label>
          <button type="button" class="skeuo-btn-secondary" id="nf-apply">Filter</button>
        </div>
      </div>

      <div class="skeuo-card list-stack">
        ${
          items.length === 0
            ? `<div class="empty-state">No notifications matching current filters.</div>`
            : items
                .map(
                  (n) => `
            <div class="row-item" style="opacity:${n.is_read ? "0.72" : "1"};">
              <div style="flex:1;">
                <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                  <strong>${esc(n.title)}</strong>
                  <span class="tag ${severityTagClass(n.severity)}">${esc(n.severity)}</span>
                  <span class="tag">${esc(n.category)}</span>
                  ${!n.is_read ? '<span class="tag tag-crimson">Unread</span>' : ""}
                </div>
                <div style="font-size:13px; margin-top:5px;">${esc(n.description)}</div>
                ${n.recommended_action ? `<div style="font-size:12px; color:var(--accent-bronze-dark); margin-top:4px;"><strong>Action:</strong> ${esc(n.recommended_action)}</div>` : ""}
                <div class="mono" style="font-size:11px; color:var(--ink-muted); margin-top:4px;">${esc(n.created_at.slice(0, 19).replace("T", " "))} UTC</div>
              </div>
              <div style="display:flex; gap:6px; flex-shrink:0;">
                ${!n.is_read ? `<button type="button" class="skeuo-btn-secondary" data-nf-read="${n.id}">${esc(t(state.lang, "markRead"))}</button>` : ""}
                ${n.related_page ? `<button type="button" class="skeuo-btn-bronze" data-nf-go="${esc(n.related_page)}">${esc(t(state.lang, "openRelated"))}</button>` : ""}
              </div>
            </div>
          `
                )
                .join("")
        }
      </div>
    `;

    document.getElementById("nf-apply").addEventListener("click", () => {
      state.notifFilters.category = document.getElementById("nf-cat").value;
      state.notifFilters.severity = document.getElementById("nf-sev").value;
      state.notifFilters.unreadOnly = document.getElementById("nf-unread").checked;
      renderCurrentPage();
    });

    document.getElementById("nf-mark-all").addEventListener("click", async () => {
      await api.markNotificationsRead({ all: true });
      toast("All notifications marked as read.");
      await refreshBootstrap(true);
      await renderCurrentPage();
    });

    document.getElementById("nf-eval").addEventListener("click", async () => {
      const r = await api.evaluateNotifications(state.activeCompanyId);
      toast(`Rule evaluation complete (${r.created} new alert(s)).`);
      await refreshBootstrap(true);
      await renderCurrentPage();
    });

    main.querySelectorAll("[data-nf-read]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await api.markNotificationsRead({ id: Number(btn.getAttribute("data-nf-read")) });
        await refreshBootstrap(true);
        await renderCurrentPage();
      });
    });

    main.querySelectorAll("[data-nf-go]").forEach((btn) => {
      btn.addEventListener("click", () => navigate(btn.getAttribute("data-nf-go")));
    });
  }

  // --- PAGE 9: SETTINGS ---
  async function renderSettings(main) {
    const s = (state.bootstrap && state.bootstrap.settings) || {};
    const sources = (state.bootstrap && state.bootstrap.dataSources) || [];
    const backupsRes = await api.getBackups();
    state.backups = backupsRes.backups || [];
    const disCats = s.disabled_notification_categories || [];

    main.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">${esc(t(state.lang, "nav_settings"))}</h1>
          <p class="page-subtitle">Workspace preferences, server-side EIA API key, alert thresholds, source health, and SQLite backups.</p>
        </div>
      </div>

      <form id="set-form" class="skeuo-card list-stack">
        <div class="section-heading"><span>Platform Preferences & Alert Thresholds</span></div>
        <div class="form-grid">
          <div class="field-group">
            <label class="field-label">Interface Language</label>
            <select name="language" class="skeuo-select">
              <option value="en"${s.language === "en" ? " selected" : ""}>English (LTR)</option>
              <option value="fr"${s.language === "fr" ? " selected" : ""}>Français (LTR)</option>
              <option value="ar"${s.language === "ar" ? " selected" : ""}>العربية (RTL)</option>
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">Default Currency</label>
            <select name="preferred_currency" class="skeuo-select">
              ${["USD", "EUR", "MAD", "GBP", "NGN", "ZAR"].map((c) => `<option value="${c}"${s.preferred_currency === c ? " selected" : ""}>${c}</option>`).join("")}
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">Default Unit</label>
            <select name="preferred_unit" class="skeuo-select">
              ${["L", "gal", "MT"].map((u) => `<option value="${u}"${s.preferred_unit === u ? " selected" : ""}>${u}</option>`).join("")}
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">Default Market</label>
            <select name="default_market" class="skeuo-select">
              ${["USA", "EUROPE", "AFRICA"].map((m) => `<option value="${m}"${s.default_market === m ? " selected" : ""}>${m}</option>`).join("")}
            </select>
          </div>
          <div class="field-group">
            <label class="field-label">EIA Open Data API Key</label>
            <div class="notice-banner">${s.has_eia_api_key ? "Configured through the server environment (.env)." : "Using the EIA demo key. To configure a personal key, add EIA_API_KEY to the local .env file and restart the Python backend."}</div>
          </div>
          <div class="field-group">
            <label class="field-label">Auto Refresh Polling (Minutes)</label>
            <input name="auto_refresh_minutes" type="number" min="15" max="1440" class="skeuo-input mono" value="${s.auto_refresh_minutes ?? 60}" />
          </div>
          <div class="field-group">
            <label class="field-label">Price Spike Alert (%)</label>
            <input name="alert_price_spike_pct" type="number" step="0.1" class="skeuo-input mono" value="${s.alert_price_spike_pct ?? 4.0}" />
          </div>
          <div class="field-group">
            <label class="field-label">Volatility Z-Score Alert</label>
            <input name="alert_volatility_z" type="number" step="0.1" class="skeuo-input mono" value="${s.alert_volatility_z ?? 2.2}" />
          </div>
          <div class="field-group">
            <label class="field-label">Min Cash Reserve Alert</label>
            <input name="alert_min_cash" type="number" step="100" class="skeuo-input mono" value="${s.alert_min_cash ?? 25000}" />
          </div>
          <div class="field-group">
            <label class="field-label">Contract Deadline Alert (Days)</label>
            <input name="alert_contract_days" type="number" min="1" max="60" class="skeuo-input mono" value="${s.alert_contract_days ?? 7}" />
          </div>
        </div>

        <div class="field-group">
          <label class="field-label">Mute Non-Critical Alert Categories (Critical errors cannot be muted)</label>
          <div style="display:flex; gap:14px; flex-wrap:wrap; padding-top:4px;">
            ${["price_movement", "volatility", "anomaly", "forecast_shift", "liquidity", "contract_deadline"]
              .map(
                (cat) => `<label style="font-size:12.5px; display:flex; align-items:center; gap:5px;"><input type="checkbox" name="disabled_cats" value="${cat}"${disCats.includes(cat) ? " checked" : ""} /> ${esc(cat)}</label>`
              )
              .join("")}
          </div>
        </div>

        <div><button type="submit" class="skeuo-btn-bronze">${esc(t(state.lang, "saveChanges"))}</button></div>
      </form>

      <div class="skeuo-card">
        <div class="section-heading"><span>Official Data Sources Status</span></div>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Source</th><th>Region</th><th>Status</th><th>Records</th><th>Last Success</th><th>Notes / Errors</th></tr></thead>
            <tbody>
              ${sources
                .map(
                  (src) => `
                <tr>
                  <td><strong>${esc(src.name)}</strong><div class="mono" style="font-size:11px; color:var(--ink-muted);">${esc(src.code)}</div></td>
                  <td>${esc(src.region)}</td>
                  <td><span class="tag ${severityTagClass(src.status)}">${esc(src.status)}</span></td>
                  <td class="mono">${src.records_count}</td>
                  <td class="mono">${esc(src.last_success_at ? src.last_success_at.slice(0, 19).replace("T", " ") : "—")}</td>
                  <td style="font-size:12px;">${esc(src.error_message || src.api_type)}</td>
                </tr>
              `
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="skeuo-card list-stack">
        <div class="section-heading">
          <span>SQLite Database Backups (${state.backups.length})</span>
          <button type="button" class="skeuo-btn-bronze" id="set-backup-btn">${esc(t(state.lang, "createBackup"))}</button>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Filename</th><th>Size (KB)</th><th>Created At</th><th></th></tr></thead>
            <tbody>
              ${
                state.backups.length === 0
                  ? `<tr><td colspan="4" class="empty-state">No backups created yet.</td></tr>`
                  : state.backups
                      .map(
                        (bk) => `
                  <tr>
                    <td class="mono">${esc(bk.filename)}</td>
                    <td class="mono">${fmtNum(bk.sizeBytes / 1024, 1)}</td>
                    <td class="mono">${esc(bk.createdAt.slice(0, 19).replace("T", " "))}</td>
                    <td><a class="skeuo-btn-secondary" href="/api/backups/${encodeURIComponent(bk.filename)}">${esc(t(state.lang, "download"))}</a></td>
                  </tr>
                `
                      )
                      .join("")
              }
            </tbody>
          </table>
        </div>
      </div>
    `;

    document.getElementById("set-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const payload = {
        language: fd.get("language"),
        preferred_currency: fd.get("preferred_currency"),
        preferred_unit: fd.get("preferred_unit"),
        default_market: fd.get("default_market"),
        auto_refresh_minutes: Number(fd.get("auto_refresh_minutes") || 60),
        alert_price_spike_pct: Number(fd.get("alert_price_spike_pct") || 4),
        alert_volatility_z: Number(fd.get("alert_volatility_z") || 2.2),
        alert_min_cash: Number(fd.get("alert_min_cash") || 25000),
        alert_contract_days: Number(fd.get("alert_contract_days") || 7),
        disabled_notification_categories: fd.getAll("disabled_cats"),
      };
      try {
        await api.updateSettings(payload);
        state.lang = payload.language;
        state.currency = payload.preferred_currency;
        state.unit = payload.preferred_unit;
        state.market = payload.default_market;
        toast("Settings saved.");
        await refreshBootstrap(true);
        await renderCurrentPage();
      } catch (err) {
        toast(err.message, true);
      }
    });

    document.getElementById("set-backup-btn").addEventListener("click", async () => {
      try {
        await api.createBackup();
        toast("SQLite backup created.");
        await renderCurrentPage();
      } catch (err) {
        toast(err.message, true);
      }
    });
  }

  // --- Global Event Wiring ---
  function bindGlobalListeners() {
    document.getElementById("mobile-menu-btn").addEventListener("click", () => toggleMobileSidebar(true));
    document.getElementById("sidebar-close-btn").addEventListener("click", () => toggleMobileSidebar(false));
    document.getElementById("sidebar-backdrop").addEventListener("click", () => toggleMobileSidebar(false));
    document.getElementById("modal-close-btn").addEventListener("click", closeModal);
    document.getElementById("bell-btn").addEventListener("click", () => navigate("notifications"));

    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        state.lang = btn.getAttribute("data-lang");
        syncTopbarAndSidebar();
        renderCurrentPage();
        try {
          await api.updateSettings({ language: state.lang });
        } catch (_e) {
          // keep UI responsive
        }
      });
    });

    document.getElementById("global-market-select").addEventListener("change", (e) => {
      state.market = e.target.value;
      const list = getCountriesForMarket(state.market);
      if (list.length) state.country = list[0].code;
      syncTopbarAndSidebar();
      renderCurrentPage();
    });

    document.getElementById("global-country-select").addEventListener("change", (e) => {
      state.country = e.target.value;
      renderCurrentPage();
    });

    document.getElementById("global-currency-select").addEventListener("change", (e) => {
      state.currency = e.target.value;
      renderCurrentPage();
    });

    document.getElementById("global-unit-select").addEventListener("change", (e) => {
      state.unit = e.target.value;
      renderCurrentPage();
    });

    document.getElementById("sidebar-company-select").addEventListener("change", (e) => {
      state.activeCompanyId = Number(e.target.value) || 0;
      state.traderModeNew = false;
      renderCurrentPage();
    });

    document.getElementById("sidebar-sync-btn").addEventListener("click", async () => {
      if (state.syncing) return;
      const btn = document.getElementById("sidebar-sync-btn");
      const lbl = document.getElementById("sidebar-sync-label");
      state.syncing = true;
      btn.disabled = true;
      lbl.textContent = t(state.lang, "syncing");
      try {
        const res = await api.syncMarkets(state.activeCompanyId);
        toast(`Sync finished (${res.recordsInserted || 0} records updated).`);
        await refreshBootstrap(true);
        await renderCurrentPage();
      } catch (err) {
        toast(err.message, true);
      } finally {
        state.syncing = false;
        btn.disabled = false;
        lbl.textContent = t(state.lang, "syncOfficialData");
      }
    });

    // Quick-jump search dropdown
    const searchInput = document.getElementById("topbar-search");
    const dd = document.getElementById("search-results-dropdown");
    searchInput.addEventListener("input", () => {
      const q = searchInput.value.trim().toLowerCase();
      if (!q) {
        dd.classList.add("hidden");
        return;
      }
      const matches = [];
      PAGES.forEach((p) => {
        const lbl = t(state.lang, p.labelKey);
        if (lbl.toLowerCase().includes(q) || p.id.includes(q)) {
          matches.push({ type: "page", label: lbl, page: p.id });
        }
      });
      ((state.bootstrap && state.bootstrap.countries) || []).forEach((c) => {
        if (c.name_en.toLowerCase().includes(q) || c.code.toLowerCase().includes(q)) {
          matches.push({ type: "country", label: `${c.code} — ${c.name_en} (${c.market_code})`, country: c.code, market: c.market_code });
        }
      });

      if (matches.length === 0) {
        dd.classList.add("hidden");
        return;
      }
      dd.innerHTML = matches
        .slice(0, 7)
        .map(
          (m, i) =>
            `<button type="button" class="search-dropdown-item" data-sr-idx="${i}"><span>${esc(m.label)}</span><span class="tag">${esc(m.type)}</span></button>`
        )
        .join("");
      dd.classList.remove("hidden");
      dd.querySelectorAll("[data-sr-idx]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const item = matches[Number(btn.getAttribute("data-sr-idx"))];
          dd.classList.add("hidden");
          searchInput.value = "";
          if (item.type === "page") navigate(item.page);
          else {
            state.market = item.market;
            state.country = item.country;
            syncTopbarAndSidebar();
            navigate("monitor");
          }
        });
      });
    });

    document.addEventListener("click", (e) => {
      if (!e.target.closest(".topbar-search-wrap")) {
        dd.classList.add("hidden");
      }
    });
  }

  async function pollNotificationStatus() {
    try {
      const res = await api.getNotifications({ unreadOnly: true });
      const items = res.items || [];
      const currentIds = new Set(items.map((item) => Number(item.id)));
      const newItems = state.hasInitialNotificationSnapshot
        ? items.filter((item) => !state.knownUnreadNotificationIds.has(Number(item.id)))
        : [];
      state.hasInitialNotificationSnapshot = true;

      if (state.bootstrap) {
        state.bootstrap.unreadNotifications = Number(res.unreadCount || items.length);
        syncTopbarAndSidebar();
      }

      if (newItems.length > 0) {
        state.knownUnreadNotificationIds = currentIds;
        const newest = newItems[0];
        toast(`New ${newest.severity || "information"} alert: ${newest.title}`);
        if (state.page === "notifications") await renderCurrentPage();
      } else {
        // Keep the baseline aligned when notifications are marked as read.
        state.knownUnreadNotificationIds = currentIds;
      }
    } catch (_err) {
      // A temporary polling failure must not interrupt the application.
    }
  }

  async function init() {
    bindGlobalListeners();
    try {
      await refreshBootstrap(false);
      await pollNotificationStatus(); // Establish the initial unread baseline without false alerts.
      await renderCurrentPage();
      if (!state.notificationPollStarted) {
        state.notificationPollStarted = true;
        window.setInterval(pollNotificationStatus, 30000);
      }
    } catch (err) {
      document.getElementById("main-content").innerHTML = `<div class="notice-banner danger"><span>Backend initialization error: ${esc(err.message)}</span></div>`;
    }
  }

  window.addEventListener("DOMContentLoaded", init);
})();
