/**
 * Main application controller for the dashboard.
 */
(function () {
  "use strict";

  // Protect route: redirect to login if no token
  if (!localStorage.getItem("access_token")) {
    window.location.replace("login.html");
    return;
  }

  const $ = (sel) => document.querySelector(sel);

  const els = {
    form: $("#search-form"),
    ticker: $("#ticker-input"),
    fromDate: $("#from-date"),
    toDate: $("#to-date"),
    sentiment: $("#sentiment-filter"),
    btnSearch: $("#btn-search"),
    btnFetch: $("#btn-fetch"),
    btnExport: $("#btn-export"),
    btnLogout: $("#btn-logout"),
    banner: $("#banner"),
    kpiTotal: $("#kpi-total"),
    kpiPositive: $("#kpi-positive"),
    kpiPositivePct: $("#kpi-positive-pct"),
    kpiNeutral: $("#kpi-neutral"),
    kpiNeutralPct: $("#kpi-neutral-pct"),
    kpiNegative: $("#kpi-negative"),
    kpiNegativePct: $("#kpi-negative-pct"),
    newsList: $("#news-list"),
    newsEmpty: $("#news-empty"),
    newsLoading: $("#news-loading"),
    newsCount: $("#news-count"),
    distEmpty: $("#dist-empty"),
    trendEmpty: $("#trend-empty"),
    demoPill: $("#demo-pill"),
    lastUpdated: $("#last-updated"),
    userLabel: $("#user-label"),
    footerModel: $("#footer-model"),
    footerMode: $("#footer-mode"),
    distCanvas: $("#distribution-chart"),
    trendCanvas: $("#trend-chart"),
  };

  function showBanner(message, type = "info") {
    els.banner.hidden = false;
    els.banner.className = `banner ${type}`;
    els.banner.textContent = message;
  }

  function hideBanner() {
    els.banner.hidden = true;
    els.banner.textContent = "";
  }

  function setLoading(isLoading) {
    els.newsLoading.hidden = !isLoading;
    els.btnSearch.disabled = isLoading;
    els.btnFetch.disabled = isLoading;
  }

  function getFilters() {
    return {
      ticker: (els.ticker.value || "").trim().toUpperCase(),
      from_date: els.fromDate.value || undefined,
      to_date: els.toDate.value || undefined,
      sentiment: els.sentiment.value || undefined,
    };
  }

  function formatDate(iso) {
    if (!iso) return "—";
    try {
      const d = new Date(iso);
      return d.toLocaleString(undefined, {
        year: "numeric",
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return iso;
    }
  }

  function renderKPIs(summary) {
    const dist = {};
    (summary.distribution || []).forEach((d) => {
      dist[d.label] = d;
    });
    els.kpiTotal.textContent = String(summary.total || 0);
    els.kpiPositive.textContent = String(dist.positive?.count ?? 0);
    els.kpiPositivePct.textContent = `${dist.positive?.percentage ?? 0}%`;
    els.kpiNeutral.textContent = String(dist.neutral?.count ?? 0);
    els.kpiNeutralPct.textContent = `${dist.neutral?.percentage ?? 0}%`;
    els.kpiNegative.textContent = String(dist.negative?.count ?? 0);
    els.kpiNegativePct.textContent = `${dist.negative?.percentage ?? 0}%`;
  }

  function renderCharts(summary) {
    const hasDist = summary.total > 0;
    els.distEmpty.hidden = hasDist;
    els.distCanvas.style.display = hasDist ? "block" : "none";
    if (hasDist && window.SentimentCharts) {
      window.SentimentCharts.renderDistributionChart(els.distCanvas, summary.distribution);
    }
    const hasTrend = (summary.trend || []).length > 0;
    els.trendEmpty.hidden = hasTrend;
    els.trendCanvas.style.display = hasTrend ? "block" : "none";
    if (hasTrend && window.SentimentCharts) {
      window.SentimentCharts.renderTrendChart(els.trendCanvas, summary.trend);
    }
  }

  function createArticleCard(item) {
    const card = document.createElement("article");
    card.className = "article-card";
    card.setAttribute("role", "listitem");

    const title = document.createElement("h3");
    title.className = "article-title";
    const link = document.createElement("a");
    link.href = item.url || "#";
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = item.title || "(no title)";
    title.appendChild(link);

    const badge = document.createElement("span");
    const label = item.sentiment?.label || "unknown";
    badge.className = `sentiment-badge ${label}`;
    badge.textContent = label;

    const meta = document.createElement("div");
    meta.className = "article-meta";

    const source = document.createElement("span");
    source.textContent = item.source || "Unknown source";
    meta.appendChild(source);

    const time = document.createElement("span");
    time.textContent = formatDate(item.published_at);
    meta.appendChild(time);

    if (item.ticker) {
      const tick = document.createElement("span");
      tick.textContent = item.ticker;
      meta.appendChild(tick);
    }

    if (item.sentiment && item.sentiment.scores) {
      const scores = document.createElement("div");
      scores.className = "article-scores";
      const s = item.sentiment.scores;
      scores.textContent = `P ${Math.round(s.positive * 100)}% · N ${Math.round(s.neutral * 100)}% · Neg ${Math.round(s.negative * 100)}%`;
      card.appendChild(title);
      card.appendChild(badge);
      card.appendChild(meta);
      card.appendChild(scores);
    } else {
      card.appendChild(title);
      card.appendChild(badge);
      card.appendChild(meta);
    }
    return card;
  }

  function renderArticles(items) {
    els.newsList.innerHTML = "";
    if (!items || items.length === 0) {
      els.newsEmpty.hidden = false;
      els.newsCount.textContent = "0";
      return;
    }
    els.newsEmpty.hidden = true;
    els.newsCount.textContent = String(items.length);
    items.forEach((item) => {
      els.newsList.appendChild(createArticleCard(item));
    });
  }

  async function refreshDashboard(keepBanner = false) {
    const filters = getFilters();
    setLoading(true);
    if (!keepBanner) hideBanner();
    try {
      const summaryParams = {};
      if (filters.ticker) summaryParams.ticker = filters.ticker;
      if (filters.from_date) summaryParams.from_date = filters.from_date + "T00:00:00Z";
      if (filters.to_date) summaryParams.to_date = filters.to_date + "T23:59:59Z";

      const newsParams = { ...filters, page: 1, page_size: 50 };
      if (filters.from_date) newsParams.from_date = filters.from_date + "T00:00:00Z";
      if (filters.to_date) newsParams.to_date = filters.to_date + "T23:59:59Z";

      const [summary, news] = await Promise.all([
        window.SentimentAPI.getDashboardSummary(summaryParams),
        window.SentimentAPI.listNews(newsParams),
      ]);

      renderKPIs(summary);
      renderArticles(news.items || []);
      try {
        renderCharts(summary);
      } catch (chartErr) {
        // Chart.js comes from a CDN – if it is blocked/offline the rest must still work
        console.warn("Charts unavailable:", chartErr);
        els.distEmpty.hidden = false;
        els.distEmpty.textContent = "Charts unavailable (Chart.js could not be loaded).";
        els.trendEmpty.hidden = false;
        els.trendEmpty.textContent = "Charts unavailable (Chart.js could not be loaded).";
      }

      if (summary.last_updated) {
        els.lastUpdated.textContent = "Updated " + formatDate(summary.last_updated);
      }
      if (summary.demo_mode) {
        els.demoPill.hidden = false;
        els.footerMode.textContent = "Demo (sample data)";
      } else {
        els.demoPill.hidden = true;
        els.footerMode.textContent = "Live provider";
      }
    } catch (err) {
      showBanner(err.message || "Failed to load dashboard", "error");
    } finally {
      setLoading(false);
    }
  }

  async function onSearch(e) {
    e.preventDefault();
    await refreshDashboard(false);
  }

  async function onFetch() {
    const ticker = (els.ticker.value || "").trim().toUpperCase();
    if (!ticker) {
      showBanner("Enter a ticker symbol first (e.g. AAPL)", "error");
      els.ticker.focus();
      return;
    }
    setLoading(true);
    hideBanner();
    try {
      const body = { ticker, max_articles: 20 };
      if (els.fromDate.value) body.from_date = els.fromDate.value + "T00:00:00Z";
      if (els.toDate.value) body.to_date = els.toDate.value + "T23:59:59Z";

      const result = await window.SentimentAPI.fetchNews(body);
      const msg = `Fetched ${result.fetched} article(s), skipped ${result.skipped_duplicates} duplicate(s).`;
      if (result.errors && result.errors.length) {
        showBanner(msg + " Some sentiment errors occurred.", "info");
      } else {
        showBanner(msg, "success");
      }
      await refreshDashboard(true);
    } catch (err) {
      showBanner(err.message || "Fetch failed", "error");
    } finally {
      setLoading(false);
    }
  }

  async function onExport() {
    try {
      const filters = getFilters();
      const params = {};
      if (filters.ticker) params.ticker = filters.ticker;
      if (filters.sentiment) params.sentiment = filters.sentiment;
      const csv = await window.SentimentAPI.exportCsv(params);
      const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `sentiment-export-${filters.ticker || "all"}-${Date.now()}.csv`;
      a.click();
      URL.revokeObjectURL(url);
      showBanner("CSV downloaded", "success");
    } catch (err) {
      showBanner(err.message || "Export failed", "error");
    }
  }

  function onLogout() {
    localStorage.removeItem("access_token");
    localStorage.removeItem("user_email");
    localStorage.removeItem("user_name");
    window.location.href = "index.html";
  }

  async function init() {
    const email = localStorage.getItem("user_email") || "";
    const name = localStorage.getItem("user_name");
    if (els.userLabel) {
      els.userLabel.textContent = name || email || "Signed in";
    }

    try {
      const health = await window.SentimentAPI.getHealth();
      els.footerModel.textContent = health.model_name || "—";
      if (health.demo_mode) {
        els.demoPill.hidden = false;
        els.footerMode.textContent = "Demo (sample data)";
      } else {
        els.footerMode.textContent = "Live provider";
      }
      // Verify token still valid
      await window.SentimentAPI.me();
    } catch (err) {
      if (err.status === 401) return; // redirect already handled
      showBanner(
        `Cannot reach the backend at ${window.SentimentAPI.API_BASE}. ` +
          "Start it with: cd backend && uvicorn app.main:app --reload --port 8000",
        "error"
      );
      els.footerMode.textContent = "Offline";
    }

    els.form.addEventListener("submit", onSearch);
    els.btnFetch.addEventListener("click", onFetch);
    if (els.btnExport) els.btnExport.addEventListener("click", onExport);
    if (els.btnLogout) els.btnLogout.addEventListener("click", onLogout);

    renderKPIs({ total: 0, distribution: [] });
    renderArticles([]);

    // Load whatever is already stored in the database
    await refreshDashboard();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
