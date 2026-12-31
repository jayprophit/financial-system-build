"use strict";
/* =====================================================================
   Financial System Build — 2026/2027 interface controller
   No dependencies. All network calls are same-origin /api/v1 JSON.
   ===================================================================== */

const DEFAULT_WATCH = ["BTC", "ETH", "SPY"];
const S = {
  token: sessionStorage.getItem("fs_token") || "",
  user: null, instruments: [], state: null, portfolio: null,
  activeTab: "dashboard", autoTimer: null, candlesBySym: {}, snapshots: [], perf: {},
  dashAi: null, watchlist: loadWatch(),
};
function loadWatch() {
  try {
    const a = JSON.parse(localStorage.getItem("fs_watchlist") || "null");
    if (Array.isArray(a) && a.length) return a;
  } catch (e) { /* ignore */ }
  return DEFAULT_WATCH.slice();
}
function saveWatch() { try { localStorage.setItem("fs_watchlist", JSON.stringify(S.watchlist)); } catch (e) { /* ignore */ } }
function ago(ts) { return ts ? String(ts).replace("T", " ").replace("Z", "") : ""; }

const $ = (id) => document.getElementById(id);
const money = (m) => (m === null || m === undefined) ? "—" : (Number(m) / 100).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const num = (n, d = 2) => (n === null || n === undefined) ? "—" : Number(n).toLocaleString(undefined, { maximumFractionDigits: d });
const esc = (s) => String(s === undefined || s === null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const PALETTE = ["#7c8cff", "#38e1ff", "#ff6ad5", "#34d399", "#fbbf24", "#fb7185", "#a78bfa", "#60a5fa"];

/* ------------------------------------------------------------ theme */
const THEME_KEY = "fs_theme", ACCENT_KEY = "fs_accent";
const THEME_LABEL = { dark: "◐ Dark", light: "◑ Light", auto: "◒ Auto" };
function resolveTheme(name) {
  if (name === "auto") return (window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches) ? "light" : "dark";
  return name;
}
function currentTheme() { return localStorage.getItem(THEME_KEY) || "auto"; }
function applyTheme(name) {
  document.documentElement.dataset.theme = resolveTheme(name);
  const label = THEME_LABEL[name] || THEME_LABEL.auto;
  if ($("themeToggle")) $("themeToggle").textContent = label;
  if ($("loginThemeToggle")) $("loginThemeToggle").textContent = label + " theme";
  redrawCharts();
}
function cycleTheme() {
  const order = ["dark", "light", "auto"];
  const next = order[(order.indexOf(currentTheme()) + 1) % order.length];
  localStorage.setItem(THEME_KEY, next);
  applyTheme(next);
  toast("Theme: " + next, "ok");
}
function applyAccent(name) {
  document.documentElement.dataset.accent = name;
  localStorage.setItem(ACCENT_KEY, name);
  if ($("accentSel")) $("accentSel").value = name;
  redrawCharts();
}
function initTheme() {
  applyTheme(currentTheme());
  applyAccent(localStorage.getItem(ACCENT_KEY) || "aurora");
  if (window.matchMedia) {
    const mq = window.matchMedia("(prefers-color-scheme: light)");
    if (mq.addEventListener) mq.addEventListener("change", () => { if (currentTheme() === "auto") applyTheme("auto"); });
  }
}

/* ------------------------------------------------------------ ui atoms */
function toast(message, kind = "ok") {
  const host = $("toasts");
  if (!host) return;
  const el = document.createElement("div");
  el.className = "toast " + kind;
  el.innerHTML = `<div>${esc(message)}</div><span class="bar"></span>`;
  host.appendChild(el);
  setTimeout(() => { el.classList.add("out"); setTimeout(() => el.remove(), 260); }, 4200);
}
function openDrawer(title, data) {
  $("drawerTitle").textContent = title;
  $("drawerBody").textContent = typeof data === "string" ? data : JSON.stringify(data, null, 2);
  $("drawer").classList.add("open");
  $("drawer").setAttribute("aria-hidden", "false");
}
function closeDrawer() {
  $("drawer").classList.remove("open");
  $("drawer").setAttribute("aria-hidden", "true");
}
function show(id, obj) {
  const n = $(id);
  if (!n) return;
  n.classList.remove("hidden");
  if (typeof obj === "string") { n.textContent = obj; return; }
  n.textContent = JSON.stringify(obj, null, 2);
  if (obj && (obj.error || obj.status === "risk_rejected" || obj.status === "policy_rejected" || obj.status === "rejected" || obj.status === "failed")) {
    toast((obj.error && obj.error.message) || obj.reason || ("Status: " + obj.status), "warn");
  } else if (id !== "aiAnalysis" && id !== "metrics") {
    toast("Done — details shown", "ok");
  }
}
function setSection(id, html) { const n = $(id); if (n) n.innerHTML = html; }
function table(cols, rows, empty = "No records.") {
  if (!rows || !rows.length) return `<div class="empty">${esc(empty)}</div>`;
  return `<table><thead><tr>${cols.map((c) => `<th>${esc(c[0])}</th>`).join("")}</tr></thead><tbody>` +
    rows.map((r) => "<tr>" + cols.map((c) => `<td>${c[2] ? c[1](r) : esc(c[1](r))}</td>`).join("") + "</tr>").join("") +
    "</tbody></table>";
}
function rowLine(k, v, cls = "") { return `<div class="row-line"><span class="k">${esc(k)}</span><span class="v ${cls}">${v}</span></div>`; }
function stat(k, v, sub = "", cls = "") {
  return `<div class="stat"><div class="k">${esc(k)}</div><div class="v ${cls}">${v}</div>${sub ? `<div class="s">${esc(sub)}</div>` : ""}</div>`;
}
function badge(n, text, cls) { if (!n) return; n.textContent = text; n.className = "pill " + (cls || ""); }

/* ------------------------------------------------------------ api */
async function api(method, path, body) {
  const res = await fetch(path, {
    method,
    headers: { "Content-Type": "application/json", ...(S.token ? { Authorization: "Bearer " + S.token } : {}) },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error((data.error && data.error.message) || res.statusText);
    err.code = (data.error && data.error.code) || "";
    err.status = res.status;
    if (res.status === 401 && S.token && path !== "/api/v1/auth/login") { logoutLocal(); }
    throw err;
  }
  return data;
}
function logoutLocal() {
  S.token = ""; S.user = null; sessionStorage.removeItem("fs_token");
  $("appView").classList.add("hidden"); $("loginView").classList.remove("hidden");
}

/* ------------------------------------------------------------ navigation + palette */
const VIEW_META = {
  dashboard: ["Dashboard", "Portfolio, health and quick actions"],
  ledger: ["Ledger", "Double-entry accounts, trial balance, journal, reconciliation"],
  trading: ["Trading", "Risk- and policy-gated paper order ticket"],
  risk: ["Risk & Alerts", "Limits, circuit breaker, protections, alerts"],
  ai: ["AI Intelligence", "Regime, models, backtests, proposals (AI proposes only)"],
  analytics: ["Analytics", "Order book, bonds, options, risk, stress, FIRE, screener, alert rules, export"],
  strategies: ["Strategies", "Registry and seven-stage promotion"],
  governance: ["Governance", "Mode, live gate, promotion gates, emergency stop"],
  simulator: ["Simulator", "Yield projection and DCA backtest (simulated)"],
  audit: ["Audit", "Hash-chained audit trail"],
  admin: ["Admin", "Users, MFA, process metrics"],
};
function switchTab(tab) {
  if (!VIEW_META[tab]) return;
  S.activeTab = tab;
  document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.dataset.tab === tab));
  $("pageTitle").textContent = VIEW_META[tab][0];
  $("pageSub").textContent = VIEW_META[tab][1];
  $("sidebar").classList.remove("open");
  window.scrollTo({ top: 0, behavior: "smooth" });
  refreshAll();
}

const PALETTE_ACTIONS = [
  ...Object.keys(VIEW_META).map((t) => ({ label: "Go to " + VIEW_META[t][0], hint: "view", run: () => switchTab(t) })),
  { label: "Refresh all data", hint: "action", run: () => refreshAll() },
  { label: "Activate emergency stop", hint: "action", run: () => act("/api/v1/system/emergency-stop", { active: true, reason: "palette" }, "Emergency stop activated") },
  { label: "Toggle theme (dark / light / auto)", hint: "action", run: () => cycleTheme() },
  { label: "Ask the analysed documents", hint: "AI", run: () => { switchTab("ai"); setTimeout(() => $("aiQuestion") && $("aiQuestion").focus(), 250); } },
  { label: "Train AI challenger model", hint: "AI", run: () => { switchTab("ai"); setTimeout(() => $("aiTrainBtn") && $("aiTrainBtn").focus(), 250); } },
  { label: "Sign out", hint: "session", run: () => $("logoutBtn").click() },
];
let paletteIndex = 0, paletteItems = [];
function openPalette() { $("palette").classList.remove("hidden"); $("paletteInput").value = ""; renderPalette(""); $("paletteInput").focus(); }
function closePalette() { $("palette").classList.add("hidden"); }
function renderPalette(query) {
  const q = query.trim().toLowerCase();
  paletteItems = PALETTE_ACTIONS.filter((a) => !q || a.label.toLowerCase().includes(q));
  if (paletteIndex >= paletteItems.length) paletteIndex = 0;
  $("paletteList").innerHTML = paletteItems.map((a, i) =>
    `<button class="palette-item ${i === paletteIndex ? "sel" : ""}" data-i="${i}"><span>${esc(a.label)}</span><span class="hint">${esc(a.hint)}</span></button>`).join("") ||
    `<div class="empty">No matching action</div>`;
}
function runPalette(i) { const a = paletteItems[i]; if (!a) return; closePalette(); a.run(); }

/* ------------------------------------------------------------ charts */
function prepCanvas(canvas, cssH) {
  const dpr = Math.max(1, window.devicePixelRatio || 1);
  const w = Math.max(160, canvas.clientWidth || canvas.parentElement.clientWidth || 320);
  const h = cssH || canvas.clientHeight || 200;
  canvas.width = Math.floor(w * dpr); canvas.height = Math.floor(h * dpr);
  canvas.style.height = h + "px";
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, w, h };
}
function cssVar(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#7c8cff"; }

function drawLine(canvas, values, opts = {}) {
  if (!canvas || !values || values.length < 2) return;
  const height = opts.height || 230;
  const { ctx, w, h } = prepCanvas(canvas, height);
  const min = Math.min(...values), max = Math.max(...values), span = (max - min) || 1;
  const pad = { l: 10, r: 10, t: 16, b: 24 };
  const x = (i) => pad.l + (i / (values.length - 1)) * (w - pad.l - pad.r);
  const y = (v) => pad.t + (1 - (v - min) / span) * (h - pad.t - pad.b);
  ctx.clearRect(0, 0, w, h);
  const accent = opts.color || cssVar("--accent"), accent2 = cssVar("--accent-2");
  ctx.strokeStyle = cssVar("--border"); ctx.lineWidth = 1;
  for (let g = 0; g < 4; g++) { const gy = pad.t + (g / 3) * (h - pad.t - pad.b); ctx.beginPath(); ctx.moveTo(pad.l, gy); ctx.lineTo(w - pad.r, gy); ctx.stroke(); }
  const grad = ctx.createLinearGradient(0, pad.t, 0, h - pad.b);
  grad.addColorStop(0, accent + "66"); grad.addColorStop(1, accent + "00");
  ctx.beginPath(); ctx.moveTo(x(0), y(values[0]));
  values.forEach((v, i) => ctx.lineTo(x(i), y(v)));
  ctx.lineTo(x(values.length - 1), h - pad.b); ctx.lineTo(x(0), h - pad.b); ctx.closePath();
  ctx.fillStyle = grad; ctx.fill();
  const line = ctx.createLinearGradient(0, 0, w, 0); line.addColorStop(0, accent); line.addColorStop(1, accent2);
  ctx.beginPath(); values.forEach((v, i) => i ? ctx.lineTo(x(i), y(v)) : ctx.moveTo(x(i), y(v)));
  ctx.strokeStyle = line; ctx.lineWidth = 2; ctx.lineJoin = "round"; ctx.stroke();
  ctx.beginPath(); ctx.arc(x(values.length - 1), y(values[values.length - 1]), 4, 0, Math.PI * 2); ctx.fillStyle = accent2; ctx.fill();
  ctx.fillStyle = cssVar("--muted"); ctx.font = "11px " + cssVar("--font");
  const lastLabel = opts.format ? opts.format(values[values.length - 1]) : String(values[values.length - 1]);
  ctx.fillText(lastLabel, w - ctx.measureText(lastLabel).width - 10, pad.t - 3);
  const hi = opts.format ? opts.format(max) : String(max), lo = opts.format ? opts.format(min) : String(min);
  ctx.fillText(hi, pad.l, pad.t - 3); ctx.fillText(lo, pad.l, h - 8);
  const firstLabel = (opts.labels && opts.labels[0]) ? String(opts.labels[0]) : "";
  const lastDate = (opts.labels && opts.labels[opts.labels.length - 1]) ? String(opts.labels[opts.labels.length - 1]) : "";
  if (firstLabel) ctx.fillText(firstLabel, pad.l, h - 8);
  if (lastDate) ctx.fillText(lastDate, w - ctx.measureText(lastDate).width - 10, h - 8);
}
function drawSpark(canvas, values, color) {
  if (!canvas || !values || values.length < 2) return;
  const { ctx, w, h } = prepCanvas(canvas, canvas.clientHeight || 30);
  const min = Math.min(...values), max = Math.max(...values), span = (max - min) || 1;
  ctx.clearRect(0, 0, w, h);
  const up = values[values.length - 1] >= values[0];
  const col = color || (up ? cssVar("--ok") : cssVar("--danger"));
  const x = (i) => (i / (values.length - 1)) * (w - 2) + 1;
  const y = (v) => 2 + (1 - (v - min) / span) * (h - 4);
  ctx.beginPath(); values.forEach((v, i) => i ? ctx.lineTo(x(i), y(v)) : ctx.moveTo(x(i), y(v)));
  ctx.strokeStyle = col; ctx.lineWidth = 1.6; ctx.lineJoin = "round"; ctx.stroke();
}
function drawEquityChart() {
  const canvas = $("equityChart");
  if (!canvas) return;
  canvas.style.height = "230px";
  const range = Number(($("equityRange") || {}).value || 0);
  let snaps = (S.snapshots || []).slice();
  if (range > 0) snaps = snaps.slice(-range);
  const vals = snaps.map((x) => Number(x.equity_minor));
  if (vals.length >= 2) {
    $("equitySourceTag").textContent = "snapshots";
    drawLine(canvas, vals, { height: 230, labels: snaps.map((x) => ago(x.ts).slice(5, 16)), format: (v) => money(v) });
    const p = S.perf || {};
    $("equityMeta").textContent = p.available
      ? `TWR ${num(p.total_return_pct, 2)}% · vol ${num(p.annualised_vol_pct, 1)}% · Sharpe ${num(p.sharpe, 2)} · max DD ${num(p.max_drawdown_pct, 2)}% · ${p.snapshots} snapshots`
      : `${vals.length} snapshots recorded`;
    return;
  }
  const c = S.candlesBySym["BTC:90"] || [];
  const mv = c.map((x) => Number(x.price_minor));
  if (mv.length >= 2) {
    $("equitySourceTag").textContent = "simulated market (fallback)";
    drawLine(canvas, mv, { height: 230, labels: c.map((x) => x.date.slice(5)), format: (v) => money(v) });
    $("equityMeta").textContent = "No equity curve yet — showing simulated BTC market. Fills or ＋ Snapshot record equity snapshots.";
  } else { $("equityMeta").textContent = "No chart data yet."; }
}
function drawAllocation() {
  const canvas = $("allocationChart");
  if (!canvas || !S.portfolio) return;
  const items = (S.portfolio.allocation || []).filter((a) => a.value_minor > 0);
  const total = items.reduce((s, a) => s + a.value_minor, 0) || 1;
  const { ctx, w, h } = prepCanvas(canvas, 200);
  const cx = w / 2, cy = h / 2, r = Math.min(w, h) / 2 - 8, inner = r * 0.62;
  ctx.clearRect(0, 0, w, h);
  let start = -Math.PI / 2;
  items.forEach((a, i) => {
    const ang = (a.value_minor / total) * Math.PI * 2;
    ctx.beginPath(); ctx.arc(cx, cy, r, start, start + ang); ctx.arc(cx, cy, inner, start + ang, start, true); ctx.closePath();
    ctx.fillStyle = PALETTE[i % PALETTE.length]; ctx.fill();
    ctx.strokeStyle = cssVar("--bg"); ctx.lineWidth = 2; ctx.stroke();
    start += ang;
  });
  $("allocationCenter").innerHTML = `<b>${esc(money(total))}</b><span>${esc((S.portfolio.base_currency || "GBP"))} equity</span>`;
  $("allocationLegend").innerHTML = items.map((a, i) =>
    `<span><i style="background:${PALETTE[i % PALETTE.length]}"></i>${esc(a.symbol)} · ${num(a.pct, 1)}%</span>`).join("") || `<span class="muted">No allocation yet</span>`;
}
function drawRiskGauge(ratio, downPct) {
  const canvas = $("dashRiskGauge");
  if (!canvas) return;
  const { ctx, w, h } = prepCanvas(canvas, 140);
  const cx = w / 2, cy = h - 16, r = Math.min(w / 2 - 14, h - 30);
  const start = Math.PI, end = 2 * Math.PI;
  const val = Math.max(0, Math.min(1, ratio));
  ctx.clearRect(0, 0, w, h);
  ctx.lineWidth = 12; ctx.lineCap = "round";
  ctx.beginPath(); ctx.arc(cx, cy, r, start, end); ctx.strokeStyle = "rgba(127,140,180,.22)"; ctx.stroke();
  ctx.beginPath(); ctx.arc(cx, cy, r, start, start + (end - start) * val);
  ctx.strokeStyle = val >= 1 ? cssVar("--danger") : val >= 0.6 ? cssVar("--warn") : cssVar("--ok"); ctx.stroke();
  if ($("dashRiskGaugeLabel")) $("dashRiskGaugeLabel").innerHTML = `<b>${num(downPct, 2)}%</b>drawdown vs limit`;
}
function redrawCharts() {
  if (S.activeTab !== "dashboard") return;
  drawEquityChart(); drawAllocation();
  if (S.portfolio) drawRiskGauge(S.gaugeRatio || 0, S.gaugeDown || 0);
  document.querySelectorAll(".kpi .spark").forEach((cv) => drawSpark(cv, JSON.parse(cv.dataset.vals || "[]")));
  document.querySelectorAll(".watch-row .wspark").forEach((cv) => drawSpark(cv, JSON.parse(cv.dataset.vals || "[]")));
}

/* ------------------------------------------------------------ refresh */
async function refreshAll() {
  if (!S.token) return;
  try {
    const reqs = [
      api("GET", "/api/v1/health"), api("GET", "/api/v1/ready"), api("GET", "/api/v1/system/state"),
      api("GET", "/api/v1/portfolio"), api("GET", "/api/v1/risk/status"), api("GET", "/api/v1/risk/limits"),
      api("GET", "/api/v1/accounts"), api("GET", "/api/v1/reports/trial-balance"), api("GET", "/api/v1/reports/balance-sheet"),
      api("GET", "/api/v1/orders"), api("GET", "/api/v1/alerts?limit=30"), api("GET", "/api/v1/strategies"),
      api("GET", "/api/v1/backtests"), api("GET", "/api/v1/journal-entries"), api("GET", "/api/v1/audit/verify"),
      api("GET", "/api/v1/audit?limit=15"), api("GET", "/api/v1/ai/proposals").catch(() => ({ proposals: [] })),
      api("GET", "/api/v1/ai/models").catch(() => ({ models: [] })),
      (S.user && S.user.role === "admin") ? api("GET", "/api/v1/users") : Promise.resolve({ users: [] }),
      api("GET", "/api/v1/portfolio/snapshots?limit=300").catch(() => ({ snapshots: [] })),
      api("GET", "/api/v1/reports/performance").catch(() => ({ available: false })),
      api("GET", "/api/v1/alert-rules").catch(() => ({ rules: [] })),
    ];
    const [health, ready, state, portfolio, risk, limits, accounts, trial, bs, orders, alerts, strategies,
      backtests, entries, auditV, audit, aiProps, aiMods, users, snapsRes, perfRes, rulesRes] = await Promise.all(reqs);
    S.snapshots = snapsRes.snapshots || []; S.perf = perfRes || {};
    S.state = state; S.portfolio = portfolio;

    /* header status */
    badge($("bMode"), "mode: " + state.mode, state.mode === "live" ? "danger" : "ok");
    badge($("bLive"), "live: " + (state.live_enabled ? "ENABLED" : "disabled"), state.live_enabled ? "warn" : "ok");
    badge($("bStop"), "stop: " + (state.emergency_stop ? "ACTIVE" : "off"), state.emergency_stop ? "danger" : "ok");
    const unack = alerts.alerts.filter((a) => !a.acknowledged).length;
    badge($("bAlerts"), "alerts: " + unack, unack ? "warn" : "ok");
    $("bUser").textContent = S.user.email + " · " + S.user.role;

    /* dashboard */
    if ($("lastRefresh")) $("lastRefresh").textContent = "updated " + new Date().toLocaleTimeString();
    await renderDashboard({ health, ready, state, portfolio, risk, limits, alerts, orders, audit, aiProps });

    /* ledger */
    $("accounts").innerHTML = table([["Code", (a) => a.code], ["Name", (a) => a.name], ["Type", (a) => a.type],
      ["Ccy", (a) => a.currency], ["Balance", (a) => a.currency === "GBP" ? money(a.balance_minor) : a.balance_minor]], accounts.accounts);
    $("trial").innerHTML = table([["Ccy", (c) => c.currency], ["Debits", (c) => c.debits], ["Credits", (c) => c.credits],
      ["Balanced", (c) => c.balanced ? "✔" : "✘"]], trial.currencies) +
      `<div class="muted small" style="margin-top:6px">Balanced: <b>${trial.balanced}</b></div>`;
    $("balanceSheet").innerHTML = table([["Ccy", (c) => c.currency], ["Assets", (c) => money(c.assets_minor)],
      ["Liabilities", (c) => money(c.liabilities_minor)], ["Equity", (c) => money(c.equity_minor)],
      ["Retained", (c) => money(c.retained_earnings_minor)], ["OK", (c) => c.balanced ? "✔" : "✘"]], bs.currencies);
    $("entries").innerHTML = table([["#", (e) => e.id], ["Ref", (e) => e.ref], ["Description", (e) => e.description],
      ["Status", (e) => e.status], ["At", (e) => e.created_at]], entries.entries);

    /* trading */
    $("orders").innerHTML = table([["#", (o) => o.id], ["Symbol", (o) => o.symbol], ["Side", (o) => o.side],
      ["Qty", (o) => o.qty], ["Mode", (o) => o.mode], ["By", (o) => o.proposed_by], ["Status", (o) => o.status],
      ["Reason", (o) => (o.reason || "").slice(0, 70)]], orders.orders);
    $("instruments").innerHTML = table([["Symbol", (i) => i.symbol], ["Name", (i) => i.name],
      ["Class", (i) => i.asset_class], ["Engine", (i) => i.engine], ["Quote ccy", (i) => i.currency],
      ["Base price (minor)", (i) => num(i.base_price_minor, 0)]], S.instruments);

    /* risk */
    $("risk").innerHTML =
      rowLine("Equity", money(risk.equity_minor)) + rowLine("Peak equity", money(risk.peak_equity_minor)) +
      rowLine("Drawdown", num(risk.drawdown_pct, 2) + "%") +
      rowLine("Realised P&L today", money(risk.realised_pnl_today_minor)) +
      rowLine("Open orders", risk.open_orders) +
      rowLine("Emergency stop", risk.emergency_stop ? "ACTIVE" : "off");
    const maxDd = Number(risk.limits["global:max_drawdown_pct"] || 15);
    const ddPct = Math.min(100, Math.max(0, (Number(risk.drawdown_pct) / maxDd) * 100));
    $("drawdownBar").style.width = ddPct + "%";
    $("drawdownLabel").textContent = `Drawdown ${num(risk.drawdown_pct, 2)}% vs limit ${maxDd}% ${risk.circuit_breaker ? "· breaker TRIPPED" : ""}`;
    $("breakerPanel").innerHTML = rowLine("Circuit breaker", risk.circuit_breaker ? "TRIPPED — " + esc(risk.circuit_breaker_reason) : "not tripped", risk.circuit_breaker ? "neg" : "pos");
    $("limits").innerHTML = table([["Scope", (l) => l.scope], ["Key", (l) => l.key], ["Value", (l) => l.value_minor],
      ["Updated by", (l) => l.updated_by], ["At", (l) => l.updated_at]], limits.limits);
    $("alerts").innerHTML = table([["#", (a) => a.id], ["Severity", (a) => a.severity], ["Code", (a) => a.code],
      ["Message", (a) => a.message], ["Ack", (a) => a.acknowledged ? "yes" : "no"]], alerts.alerts);

    /* AI */
    $("aiProposals").innerHTML = aiProps.proposals.length ? table([["#", (p) => p.id], ["Symbol", (p) => p.symbol], ["Side", (p) => p.side],
      ["Qty", (p) => p.qty], ["Mode", (p) => p.mode], ["Regime", (p) => p.regime], ["Conf", (p) => p.confidence],
      ["Status", (p) => p.status], ["Order", (p) => p.order_id || "—"], ["Actions", (p) => {
        let b = "";
        if (p.status === "proposed") b += `<button class="btn secondary tiny" data-ai="approve" data-id="${p.id}">Approve</button> <button class="btn ghost tiny" data-ai="reject" data-id="${p.id}">Reject</button> `;
        if (p.status === "approved") b += `<button class="btn primary tiny" data-ai="execute" data-id="${p.id}">Execute</button> `;
        b += `<button class="btn ghost tiny" data-ai-view="${p.id}">ℹ</button>`;
        return b;
      }, true]], aiProps.proposals) : `<div class="empty">No AI proposals yet.</div>`;
    $("aiModels").innerHTML = aiMods.models.length ? table([["#", (m) => m.id], ["Name", (m) => m.name], ["v", (m) => m.version],
      ["Kind", (m) => m.kind], ["Status", (m) => m.status], ["Val accuracy", (m) => (m.metrics && m.metrics.validation) ? m.metrics.validation.accuracy : "—"],
      ["Seed", (m) => m.seed], ["Data hash", (m) => (m.data_hash || "").slice(0, 10)],
      ["Actions", (m) => (m.status === "challenger" && S.user.role === "admin") ? `<button class="btn secondary tiny" data-ai-promote="${m.id}">Promote</button>` : "", true]], aiMods.models) : `<div class="empty">No models trained yet.</div>`;
    S.aiProposals = aiProps.proposals;

    /* strategies */
    $("strategies").innerHTML = strategies.strategies.length ? strategies.strategies.map((st) =>
      `<div class="strategy-card"><div class="head"><b>${esc(st.name)}</b><span class="tag">${esc(st.kind)}</span><span class="tag ${st.status === "approved" ? "sim" : ""}">${esc(st.status)}</span>
       <span class="muted small" style="margin-left:auto">${esc(JSON.stringify(st.params))}</span></div>
       <div class="stages">${st.stages.map((g) => `<span class="stage ${g.completed ? "done" : ""}">${esc(g.stage)} ${g.completed ? "✔" : "·"}</span>`).join("")}</div>
       ${st.kind !== "manual" ? `<button class="btn secondary tiny" data-backtest="${st.id}" style="margin-top:8px">Run backtest</button>` : ""}</div>`).join("") : `<div class="empty">No strategies yet.</div>`;
    $("backtests").innerHTML = table([["#", (b) => b.id], ["Strategy", (b) => b.strategy_id], ["Symbol", (b) => b.symbol],
      ["Invested", (b) => b.metrics.invested_minor], ["Final", (b) => b.metrics.final_value_minor],
      ["Return %", (b) => b.metrics.total_return_pct], ["Max DD %", (b) => b.metrics.max_drawdown_pct],
      ["Simulated", (b) => b.metrics.simulated ? "yes" : "no"]], backtests.backtests);

    /* governance */
    $("sysState").innerHTML =
      rowLine("Mode", "<b>" + esc(state.mode) + "</b>") +
      rowLine("Live enabled", state.live_enabled ? "YES" : "no") +
      rowLine("Emergency stop", state.emergency_stop ? "ACTIVE — " + esc(state.halted_reason) : "off") +
      rowLine("Terms version", esc(state.terms_version)) +
      rowLine("Promotion complete", state.promotion_complete ? "yes" : "no");
    $("gates").innerHTML = state.promotion_gates.map((g) =>
      rowLine(g.stage, g.completed ? "✔ complete" : "— pending", g.completed ? "pos" : "")).join("");

    /* audit */
    $("auditVerify").innerHTML = rowLine("Audit chain",
      `<b style="color:${auditV.valid ? "var(--ok)" : "var(--danger)"}">${auditV.valid ? "valid" : "TAMPERED"} (${auditV.records_checked} records)</b>`);
    $("audit").innerHTML = table([["#", (a) => a.id], ["Time", (a) => a.ts], ["Actor", (a) => a.actor], ["Action", (a) => a.action]], audit.audit);

    /* admin */
    $("users").innerHTML = S.user.role === "admin" ? table([["#", (u) => u.id], ["Email", (u) => u.email], ["Role", (u) => u.role],
      ["Disabled", (u) => u.disabled ? "yes" : "no"]], users.users) : `<div class="empty">Administrator role required.</div>`;
    if ($("mfaStatus")) $("mfaStatus").textContent = S.user.mfa_enabled ? "MFA is enabled on your account." : (S.user.mfa_pending ? "MFA enrollment pending activation." : "MFA is not enabled.");

    /* alert rules table */
    if ($("rulesTable")) {
      $("rulesTable").innerHTML = table([["#", (r) => r.id], ["Name", (r) => r.name], ["Kind", (r) => r.kind],
        ["Symbol", (r) => r.symbol || "—"], ["Threshold", (r) => r.threshold], ["Last triggered", (r) => r.last_triggered_at || "—"],
        ["", (r) => `<button class="btn ghost tiny" data-rule-del="${r.id}">Delete</button>`, true]], rulesRes.rules || [], "No alert rules yet.");
    }

    /* metrics */
    if (S.activeTab === "admin") {
      try { $("metrics").textContent = JSON.stringify(await api("GET", "/api/v1/metrics"), null, 2); } catch (e) { /* ignore */ }
    }
  } catch (e) {
    if (e.status === 401) logoutLocal();
    else toast(e.message || "Refresh failed", "error");
  }
}

/* ------------------------------------------------------------ dashboard */
async function ensureCandles(symbol, days) {
  const key = symbol + ":" + days;
  if (S.candlesBySym[key]) return S.candlesBySym[key];
  try {
    const r = await api("GET", `/api/v1/prices/${encodeURIComponent(symbol)}/candles?days=${days}`);
    S.candlesBySym[key] = r.candles || [];
  } catch (e) { S.candlesBySym[key] = []; }
  return S.candlesBySym[key];
}
function greetingText() {
  const h = new Date().getHours();
  const part = h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
  return part + ", " + (S.user ? S.user.email.split("@")[0] : "");
}
function renderDashboard(d) {
  const { health, ready, portfolio, risk, limits, alerts, orders, audit, aiProps } = d;
  if ($("dashGreeting")) $("dashGreeting").textContent = greetingText();
  const equity = Number(portfolio.equity_minor) || 0;
  const upnl = Number(portfolio.unrealised_pnl_minor) || 0;
  const rpnl = Number(portfolio.realised_pnl_minor) || 0;
  const eqSeries = (S.snapshots || []).map((x) => Number(x.equity_minor));
  const delta = eqSeries.length >= 2 && eqSeries[0] > 0 ? ((eqSeries[eqSeries.length - 1] / eqSeries[0]) - 1) * 100 : null;
  const ddLimit = Number((risk.limits || {})["global:max_drawdown_pct"] || 15) || 15;
  S.gaugeRatio = Math.min(1, Math.max(0, Number(risk.drawdown_pct) / ddLimit));
  S.gaugeDown = Number(risk.drawdown_pct);
  const kpi = $("kpiGrid");
  if (kpi) {
    kpi.innerHTML = `
      <div class="kpi"><div class="k">Equity ${delta === null ? "" : `<span class="delta ${delta >= 0 ? "up" : "down"}">${delta >= 0 ? "+" : ""}${num(delta, 2)}%</span>`}</div>
        <div class="v">${esc(money(equity))} <small class="muted">${esc(portfolio.base_currency)}</small></div>
        <div class="s">simulated valuation · ${eqSeries.length} snapshots</div>
        <canvas class="spark" data-vals='${JSON.stringify(eqSeries.slice(-30))}' aria-hidden="true"></canvas></div>
      <div class="kpi"><div class="k">Cash</div><div class="v">${esc(money(portfolio.cash_minor))}</div><div class="s">ledger account 1000</div></div>
      <div class="kpi"><div class="k">Positions</div><div class="v">${esc(money(portfolio.positions_value_minor))}</div><div class="s">${(portfolio.positions || []).length} open</div></div>
      <div class="kpi"><div class="k">Unrealised P&L</div><div class="v ${upnl >= 0 ? "pos" : "neg"}">${esc(money(upnl))}</div><div class="s">vs average cost</div></div>
      <div class="kpi"><div class="k">Realised P&L</div><div class="v ${rpnl >= 0 ? "pos" : "neg"}">${esc(money(rpnl))}</div><div class="s">ledger income − expense</div></div>
      <div class="kpi"><div class="k">Drawdown</div><div class="v ${risk.drawdown_pct > 0 ? "neg" : "pos"}">${num(risk.drawdown_pct, 2)}%</div><div class="s">peak ${esc(money(risk.peak_equity_minor))} · limit ${ddLimit}%</div></div>`;
    drawSpark(kpi.querySelector(".spark"), eqSeries.slice(-30));
  }
  $("healthPanel").innerHTML =
    rowLine("Service", esc(health.status) + " · v" + esc(health.version)) +
    rowLine("Database", health.database ? "ok" : "down") +
    rowLine("Migrations", `<span class="mono">${esc(ready.migrations.join(", "))}</span>`) +
    rowLine("Live adapter", esc(health.live_adapter)) +
    rowLine("Market data", health.simulated_data ? "simulated" : "live");

  /* risk widget */
  const breakerTag = $("dashBreakerTag");
  if (breakerTag) { breakerTag.textContent = risk.circuit_breaker ? "BREAKER TRIPPED" : "breaker armed"; breakerTag.className = "tag " + (risk.circuit_breaker ? "danger" : "sim"); }
  drawRiskGauge(S.gaugeRatio, S.gaugeDown);
  const lim = risk.limits || {};
  const openMax = Number(lim["global:max_open_orders"] || 0) || 1;
  const lossMax = Number(lim["global:max_daily_loss_minor"] || 0) || 1;
  const lossUsed = Math.max(0, -Number(risk.realised_pnl_today_minor || 0));
  const positions = (portfolio.positions || []);
  const largest = positions.reduce((m, p) => Math.max(m, Number(p.value_minor) || 0), 0);
  const concPct = equity > 0 ? (largest / equity) * 100 : 0;
  const concMax = Number(lim["global:max_asset_class_pct"] || 60) || 60;
  const bars = [
    ["Open orders", risk.open_orders, openMax, risk.open_orders / openMax],
    ["Daily loss used", money(lossUsed), money(lossMax), lossUsed / lossMax],
    ["Drawdown vs limit", num(risk.drawdown_pct, 2) + "%", ddLimit + "%", Number(risk.drawdown_pct) / ddLimit],
    ["Largest position vs cap", num(concPct, 1) + "%", concMax + "%", concPct / concMax],
  ];
  $("dashLimitBars").innerHTML = bars.map(([lbl, val, max, ratio]) => {
    const pct = Math.max(0, Math.min(100, ratio * 100));
    const cls = ratio >= 1 ? "danger" : ratio >= 0.6 ? "warn" : "";
    return `<div class="bar-row"><div class="lbl"><span>${esc(lbl)}</span><span>${esc(val)} / ${esc(max)}</span></div>
      <div class="bar-track"><div class="bar-fill ${cls}" style="width:${pct.toFixed(1)}%"></div></div></div>`;
  }).join("");

  /* positions */
  $("positionsTable").innerHTML = table([["Symbol", (p) => p.symbol], ["Qty", (p) => p.qty], ["Avg", (p) => money(p.avg_cost_minor)],
    ["Value", (p) => money(p.value_minor)], ["P&L", (p) => `<span style="color:${p.unrealised_pnl_minor >= 0 ? "var(--ok)" : "var(--danger)"}">${money(p.unrealised_pnl_minor)}</span>`, true]],
    positions, "No open positions.");

  /* alerts */
  const unackAlerts = (alerts.alerts || []).filter((a) => !a.acknowledged).slice(0, 6);
  $("dashAlerts").innerHTML = unackAlerts.length ? unackAlerts.map((a) =>
    `<div class="feed-item"><span class="dot ${a.severity === "critical" ? "danger" : "warn"}"></span>
      <span class="ftext"><b>${esc(a.code)}</b> — ${esc(a.message)}</span><span class="ftime">${esc(ago(a.ts).slice(5, 16))}</span></div>`).join("")
    : `<div class="feed-empty">No unacknowledged alerts.</div>`;

  /* activity feed */
  const acts = [];
  (orders.orders || []).slice(0, 6).forEach((o) => acts.push({
    ts: o.created_at, kind: o.status === "filled" ? "ok" : (o.status.includes("rejected") ? "warn" : ""),
    text: `Order #${o.id} ${esc(o.symbol)} ${esc(o.side)} ${esc(o.qty)} → ${esc(o.status)}${o.reason ? " (" + esc(String(o.reason).slice(0, 48)) + ")" : ""}`,
  }));
  (audit.audit || []).slice(0, 10).forEach((a) => acts.push({
    ts: a.ts, kind: a.action.includes("emergency") || a.action.includes("rejected") ? "warn" : "",
    text: `${esc(a.action)} · ${esc(a.actor)}`,
  }));
  acts.sort((x, y) => String(y.ts).localeCompare(String(x.ts)));
  $("activityFeed").innerHTML = acts.length ? acts.slice(0, 9).map((a) =>
    `<div class="feed-item"><span class="dot ${a.kind}"></span><span class="ftext">${a.text}</span><span class="ftime">${esc(ago(a.ts).slice(5, 16))}</span></div>`).join("")
    : `<div class="feed-empty">No activity yet.</div>`;

  /* market data widgets (async) */
  loadDashboardMarket(d);
}
async function loadDashboardMarket(d) {
  /* movers + fallback chart data */
  const syms = S.instruments.filter((i) => i.asset_class !== "cash").map((i) => i.symbol);
  const [btc90] = await Promise.all([ensureCandles("BTC", 90), ...syms.map((sym) => ensureCandles(sym, 31))]);
  drawEquityChart(); drawAllocation();
  const movers = syms.map((sym) => {
    const c = S.candlesBySym[sym + ":31"] || [];
    const vals = c.map((x) => Number(x.price_minor));
    const last = vals[vals.length - 1] || 0;
    const chg1 = vals.length > 1 ? ((last / vals[vals.length - 2]) - 1) * 100 : 0;
    const chg7 = vals.length > 7 ? ((last / vals[vals.length - 8]) - 1) * 100 : 0;
    const chg30 = vals.length > 1 ? ((last / vals[0]) - 1) * 100 : 0;
    const inst = S.instruments.find((i) => i.symbol === sym) || {};
    return { sym, name: inst.name || sym, aclass: inst.asset_class || "", last, chg1, chg7, chg30, vals };
  });
  movers.sort((a, b) => b.chg7 - a.chg7);
  S.movers = movers;
  const arrow = (v) => `<span style="color:${v >= 0 ? "var(--ok)" : "var(--danger)"}">${v >= 0 ? "▲" : "▼"} ${num(Math.abs(v), 2)}%</span>`;
  $("movers").innerHTML = table([["Symbol", (m) => m.sym], ["Name", (m) => m.name], ["Class", (m) => m.aclass],
    ["Price", (m) => money(m.last)], ["1d", (m) => arrow(m.chg1), true], ["7d", (m) => arrow(m.chg7), true], ["30d", (m) => arrow(m.chg30), true]], movers);

  /* watchlist */
  const watch = $("watchlist");
  if (watch) {
    S.watchlist = S.watchlist.filter((sym) => syms.includes(sym));
    if (!S.watchlist.length) S.watchlist = DEFAULT_WATCH.filter((sym) => syms.includes(sym)).slice(0, 3);
    const rows = [];
    for (const sym of S.watchlist) {
      const c = await ensureCandles(sym, 14);
      const vals = c.map((x) => Number(x.price_minor));
      const last = vals[vals.length - 1] || 0;
      const chg = vals.length > 1 ? ((last / vals[0]) - 1) * 100 : 0;
      rows.push(`<div class="watch-row" data-watch="${esc(sym)}">
        <span class="wsym">${esc(sym)}</span>
        <canvas class="wspark" data-vals='${JSON.stringify(vals)}' aria-hidden="true"></canvas>
        <span class="wprice">${esc(money(last))}</span>
        <span class="wchg ${chg >= 0 ? "up" : "down"}">${chg >= 0 ? "+" : ""}${num(chg, 2)}%</span>
        <button class="wdel" data-watch-del="${esc(sym)}" title="Remove ${esc(sym)}" aria-label="Remove ${esc(sym)}">✕</button></div>`);
    }
    watch.innerHTML = rows.join("") || `<div class="feed-empty">Watchlist is empty — add a symbol.</div>`;
    watch.querySelectorAll(".wspark").forEach((cv) => drawSpark(cv, JSON.parse(cv.dataset.vals || "[]")));
  }

  /* dashboard AI card */
  await renderDashAi();
  if ($("allocationChart")) drawAllocation();
}
async function renderDashAi() {
  const body = $("dashAiBody");
  if (!body) return;
  const sym = ($("dashAiSym") && $("dashAiSym").value) || "BTC";
  body.innerHTML = `<div class="skeleton" style="height:64px"></div>`;
  try {
    const a = await api("GET", `/api/v1/ai/analyze/${encodeURIComponent(sym)}`);
    S.dashAi = a;
    const pred = a.prediction;
    const prob = pred ? pred.probability_up : 0.5;
    body.innerHTML = `
      <div class="chips">
        <span class="pill">${esc(a.regime.label)}</span>
        <span class="pill">VaR95 ${num(a.risk_forecast.var95_1d_pct, 2)}%</span>
        <span class="pill">vol ${num(a.features.vol20_annualised_pct, 1)}%</span>
        ${pred ? `<span class="pill ${pred.suggested_side === "buy" ? "ok" : pred.suggested_side === "sell" ? "danger" : ""}">AI ${esc(pred.suggested_side)} · ${num(pred.confidence * 100, 0)}%</span>` : `<span class="pill warn">no champion model</span>`}
      </div>
      ${pred ? `<div class="prob"><div class="prob-fill" style="width:${(prob * 100).toFixed(1)}%"></div></div>
        <div class="prob-scale"><span>P(down) ${num((1 - prob) * 100, 1)}%</span><span>P(up) ${num(prob * 100, 1)}%</span></div>`
        : `<div class="muted small">Train a challenger model in the AI tab to enable predictions.</div>`}
      <div class="muted small">${esc(a.regime.reasons[0])}</div>
      <div class="muted small">Model: ${pred ? esc(pred.model_name + " v" + pred.version) : "—"} · AI proposes only · simulated data</div>`;
  } catch (e) {
    body.innerHTML = `<div class="feed-empty">AI analysis unavailable: ${esc(e.message)}</div>`;
  }
}
function startAutoRefresh() {
  if (S.autoTimer) { clearInterval(S.autoTimer); S.autoTimer = null; }
  const secs = Number(localStorage.getItem("fs_autorefresh") || "0");
  if (secs > 0) S.autoTimer = setInterval(() => { if (S.token && !document.hidden) refreshAll(); }, secs * 1000);
}

/* ------------------------------------------------------------ actions */
async function act(path, body, okMessage, method = "POST") {
  try {
    const res = await api(method, path, body);
    if (okMessage) toast(okMessage, "ok");
    await refreshAll();
    return res;
  } catch (e) {
    toast(e.message || "Action failed", "error");
    throw e;
  }
}

/* ------------------------------------------------------------ auth */
async function enterApp() {
  S.user = await api("GET", "/api/v1/me");
  $("loginView").classList.add("hidden");
  $("appView").classList.remove("hidden");
  const inst = await api("GET", "/api/v1/instruments");
  S.instruments = inst.instruments;
  const opts = S.instruments.filter((i) => i.asset_class !== "cash").map((i) => `<option value="${esc(i.symbol)}">${esc(i.symbol)} — ${esc(i.name)}</option>`).join("");
  ["osym", "bsym", "psym", "aisym", "aipsym", "aitrainsym", "aibtsym", "dashAiSym", "watchSym", "obSym", "ruleSymbol", "divSym", "anomSym", "wfSymbol"].forEach((id) => { if ($(id)) $(id).innerHTML = opts; });
  if ($("dashAiSym")) $("dashAiSym").value = "BTC";
  startAutoRefresh();
  switchTab("dashboard");
}
async function doLogin() {
  try {
    $("loginError").textContent = "";
    const data = await api("POST", "/api/v1/auth/login", { email: $("email").value, password: $("password").value });
    S.token = data.token; sessionStorage.setItem("fs_token", data.token);
    toast("Welcome back, " + data.user.email, "ok");
    await enterApp();
  } catch (e) { $("loginError").textContent = e.message; }
}

/* ------------------------------------------------------------ wires */
window.addEventListener("DOMContentLoaded", () => {
  initTheme();
  $("loginBtn").addEventListener("click", doLogin);
  $("password").addEventListener("keydown", (ev) => { if (ev.key === "Enter") doLogin(); });
  $("email").addEventListener("keydown", (ev) => { if (ev.key === "Enter") doLogin(); });
  $("loginThemeToggle").addEventListener("click", cycleTheme);
  $("themeToggle").addEventListener("click", cycleTheme);
  $("accentSel").addEventListener("change", (ev) => { applyAccent(ev.target.value); toast("Accent: " + ev.target.value, "ok"); });
  $("logoutBtn").addEventListener("click", async () => { try { await api("POST", "/api/v1/auth/logout", {}); } catch (e) { /* ignore */ } logoutLocal(); });
  $("menuBtn").addEventListener("click", () => $("sidebar").classList.toggle("open"));
  $("tabs").addEventListener("click", (ev) => { const b = ev.target.closest("button[data-tab]"); if (b) switchTab(b.dataset.tab); });
  document.addEventListener("click", (ev) => { const g = ev.target.closest("[data-goto]"); if (g) switchTab(g.dataset.goto); });
  $("drawerClose").addEventListener("click", closeDrawer);
  $("paletteBtn").addEventListener("click", openPalette);
  $("paletteInput").addEventListener("input", (ev) => { paletteIndex = 0; renderPalette(ev.target.value); });
  $("paletteInput").addEventListener("keydown", (ev) => {
    if (ev.key === "ArrowDown") { paletteIndex = Math.min(paletteItems.length - 1, paletteIndex + 1); renderPalette($("paletteInput").value); ev.preventDefault(); }
    else if (ev.key === "ArrowUp") { paletteIndex = Math.max(0, paletteIndex - 1); renderPalette($("paletteInput").value); ev.preventDefault(); }
    else if (ev.key === "Enter") { runPalette(paletteIndex); ev.preventDefault(); }
    else if (ev.key === "Escape") closePalette();
  });
  $("paletteList").addEventListener("click", (ev) => { const b = ev.target.closest("[data-i]"); if (b) runPalette(Number(b.dataset.i)); });
  $("palette").addEventListener("click", (ev) => { if (ev.target === $("palette")) closePalette(); });
  document.addEventListener("keydown", (ev) => {
    if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === "k") { ev.preventDefault(); $("palette").classList.contains("hidden") ? openPalette() : closePalette(); }
    if (ev.key === "Escape") { closePalette(); closeDrawer(); $("sidebar").classList.remove("open"); }
  });
  /* dashboard controls */
  $("snapshotBtn").addEventListener("click", async () => { try { const s = await api("POST", "/api/v1/portfolio/snapshot", {}); toast("Snapshot recorded · equity " + money(s.equity_minor), "ok"); await refreshAll(); } catch (e) { toast(e.message, "error"); } });
  $("equityRange").addEventListener("change", drawEquityChart);
  $("dashAiSym").addEventListener("change", renderDashAi);
  $("dashAiGo").addEventListener("click", () => { const sym = $("dashAiSym").value; switchTab("ai"); setTimeout(() => { if ($("aisym")) { $("aisym").value = sym; $("aiAnalyzeBtn").click(); } }, 200); });
  $("dashAiPropose").addEventListener("click", async () => {
    const sym = $("dashAiSym").value;
    try { const p = await api("POST", "/api/v1/ai/proposals", { symbol: sym, mode: "paper" }); toast("AI proposal #" + p.id + " created — approve it in the AI tab", "ok"); switchTab("ai"); await refreshAll(); }
    catch (e) { toast(e.message, "error"); }
  });
  $("watchAddBtn").addEventListener("click", async () => { const sym = $("watchSym").value; if (sym && !S.watchlist.includes(sym)) { S.watchlist.push(sym); saveWatch(); await refreshAll(); toast(sym + " added to watchlist", "ok"); } });
  $("watchlist").addEventListener("click", async (ev) => { const b = ev.target.closest("[data-watch-del]"); if (!b) return; S.watchlist = S.watchlist.filter((x) => x !== b.dataset.watchDel); saveWatch(); await refreshAll(); });
  $("autoRefreshSel").addEventListener("change", (ev) => { localStorage.setItem("fs_autorefresh", ev.target.value); startAutoRefresh(); toast("Auto refresh: " + (ev.target.value === "0" ? "off" : ev.target.value + "s"), "ok"); });
  const ar = localStorage.getItem("fs_autorefresh") || "0"; if ($("autoRefreshSel")) $("autoRefreshSel").value = ar; startAutoRefresh();
  let rz = null;
  window.addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(redrawCharts, 180); });

  /* dashboard quick actions */
  $("qaRefresh").addEventListener("click", async () => { await refreshAll(); toast("All data refreshed", "ok"); });
  $("qaStop").addEventListener("click", () => act("/api/v1/system/emergency-stop", { active: true, reason: "dashboard quick stop" }, "Emergency stop activated").catch(() => {}));

  /* ledger */
  $("postEntryBtn").addEventListener("click", async () => {
    try {
      let lines; try { lines = JSON.parse($("jlines").value); } catch (e) { throw new Error("Lines must be valid JSON"); }
      const entry = await api("POST", "/api/v1/journal-entries", { ref: $("jref").value || "ui-" + Date.now(), description: $("jdesc").value || "Manual journal entry", lines });
      show("entryResult", entry); toast("Journal entry posted", "ok"); await refreshAll();
    } catch (e) { show("entryResult", "Error: " + e.message); toast(e.message, "error"); }
  });
  $("reconBtn").addEventListener("click", async () => {
    try {
      let lines; try { lines = JSON.parse($("rlines").value); } catch (e) { throw new Error("Statement lines must be valid JSON"); }
      const report = await api("POST", "/api/v1/reconciliation", { statement_ref: $("rref").value || "statement-" + Date.now(), lines });
      show("reconResult", report); toast(report.reconciled ? "Reconciled cleanly" : "Reconciliation found differences", report.reconciled ? "ok" : "warn"); await refreshAll();
    } catch (e) { show("reconResult", "Error: " + e.message); toast(e.message, "error"); }
  });

  /* trading */
  $("placeOrderBtn").addEventListener("click", async () => {
    try {
      const body = { client_order_id: $("oid").value || "ui-" + Date.now(), symbol: $("osym").value, side: $("oside").value,
        qty: parseFloat($("oqty").value), order_type: $("otype").value, mode: $("omode").value, proposed_by: $("oby").value,
        time_in_force: $("otif").value };
      if (body.order_type === "limit" || body.order_type === "stop_limit") body.limit_price_minor = parseInt($("olimit").value, 10);
      if (body.order_type === "stop" || body.order_type === "stop_limit") body.stop_price_minor = parseInt($("ostop").value, 10);
      const order = await api("POST", "/api/v1/orders", body);
      show("orderResult", order);
      toast("Order " + order.status + (order.reason ? " — " + order.reason.slice(0, 80) : ""), (order.status === "filled" || order.status === "accepted") ? "ok" : "warn");
      await refreshAll();
    } catch (e) { show("orderResult", "Error: " + e.message); toast(e.message, "error"); }
  });

  /* risk */
  $("limitBtn").addEventListener("click", async () => {
    try {
      const res = await api("PUT", "/api/v1/risk/limits", { scope: $("lscope").value, key: $("lkey").value, value_minor: parseInt($("lval").value, 10) });
      show("limitResult", res); toast("Limit updated and audited", "ok"); await refreshAll();
    } catch (e) { show("limitResult", "Error: " + e.message); toast(e.message, "error"); }
  });
  $("protectBtn").addEventListener("click", async () => {
    try {
      const body = {};
      if ($("psl").value) body.stop_loss_minor = parseInt($("psl").value, 10);
      if ($("ptp").value) body.take_profit_minor = parseInt($("ptp").value, 10);
      const res = await api("PUT", `/api/v1/positions/${encodeURIComponent($("psym").value)}/protection`, body);
      show("protectResult", res); toast("Protection set", "ok"); await refreshAll();
    } catch (e) { show("protectResult", "Error: " + e.message); toast(e.message, "error"); }
  });
  $("evalProtectBtn").addEventListener("click", async () => {
    try { show("protectResult", await api("POST", "/api/v1/risk/protections/evaluate", {})); await refreshAll(); }
    catch (e) { show("protectResult", "Error: " + e.message); }
  });
  $("cbResetBtn").addEventListener("click", async () => {
    try { show("cbResult", await api("POST", "/api/v1/risk/circuit-breaker/reset", { reason: $("cbReason").value })); toast("Circuit breaker reset", "ok"); await refreshAll(); }
    catch (e) { show("cbResult", "Error: " + e.message); }
  });

  /* AI */
  $("aiAnalyzeBtn").addEventListener("click", async () => {
    try {
      const a = await api("GET", `/api/v1/ai/analyze/${encodeURIComponent($("aisym").value)}`);
      $("aiSummary").innerHTML = [
        `<span class="pill">${esc(a.regime.label)}</span>`,
        `<span class="pill">RSI ${num(a.features.rsi14, 1)}</span>`,
        `<span class="pill">vol ${num(a.features.vol20_annualised_pct, 1)}%</span>`,
        `<span class="pill">VaR95 ${num(a.risk_forecast.var95_1d_pct, 2)}%</span>`,
        a.prediction ? `<span class="pill ${a.prediction.suggested_side === "buy" ? "ok" : a.prediction.suggested_side === "sell" ? "danger" : ""}">AI: ${esc(a.prediction.suggested_side)} (${num(a.prediction.confidence * 100, 0)}%)</span>` : `<span class="pill warn">no champion model</span>`,
      ].join("");
      show("aiAnalysis", a);
    } catch (e) { show("aiAnalysis", "Error: " + e.message); toast(e.message, "error"); }
  });
  $("aiProposeBtn").addEventListener("click", async () => {
    try {
      const body = { symbol: $("aipsym").value, mode: $("aipmode").value };
      if ($("aipside").value) body.side = $("aipside").value;
      if ($("aipnotional").value) body.notional_minor = parseInt($("aipnotional").value, 10);
      const p = await api("POST", "/api/v1/ai/proposals", body);
      show("aiProposalResult", p);
      toast("AI proposal created — awaiting human approval", "ok");
      await refreshAll();
    } catch (e) { show("aiProposalResult", "Error: " + e.message); toast(e.message, "error"); }
  });
  $("aiTrainBtn").addEventListener("click", async () => {
    try {
      const m = await api("POST", "/api/v1/ai/experiments", { symbol: $("aitrainsym").value, name: $("aitrainname").value,
        lookback: parseInt($("aitrainlookback").value, 10), seed: parseInt($("aitrainseed").value, 10) });
      show("aiTrainResult", m); toast(`Challenger trained: ${m.name} v${m.version} (${m.status}, val acc ${m.metrics.validation.accuracy})`, "ok");
      await refreshAll();
    } catch (e) { show("aiTrainResult", "Error: " + e.message); toast(e.message, "error"); }
  });
  $("aiBacktestBtn").addEventListener("click", async () => {
    try {
      const r = await api("POST", "/api/v1/ai/backtests", { strategy: $("aibtstrategy").value, symbol: $("aibtsym").value,
        days: parseInt($("aibtdays").value, 10), fee_bps: parseInt($("aibtfee").value, 10) });
      show("aiBacktestResult", r); toast(`Backtest: ${r.total_return_pct}% vs benchmark ${r.benchmark_buy_hold_return_pct}% (simulated)`, "ok");
    } catch (e) { show("aiBacktestResult", "Error: " + e.message); }
  });
  $("aiProposals").addEventListener("click", async (ev) => {
    const view = ev.target.closest("button[data-ai-view]");
    if (view) { const p = (S.aiProposals || []).find((x) => x.id === Number(view.dataset.aiView)); if (p) openDrawer("AI proposal #" + p.id, p); return; }
    const btn = ev.target.closest("button[data-ai]");
    if (!btn) return;
    try {
      const res = await api("POST", `/api/v1/ai/proposals/${btn.dataset.id}/${btn.dataset.ai}`, {});
      show("aiProposalResult", res);
      toast("Proposal " + (res.status || (res.proposal && res.proposal.status) || btn.dataset.ai), "ok");
      await refreshAll();
    } catch (e) { toast(e.message, "error"); }
  });
  $("aiModels").addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-ai-promote]");
    if (!btn) return;
    try { show("aiTrainResult", await api("POST", `/api/v1/ai/models/${btn.dataset.aiPromote}/promote`, { reason: "dashboard" })); toast("Model promoted to champion", "ok"); await refreshAll(); }
    catch (e) { show("aiTrainResult", "Error: " + e.message); }
  });
  $("aiAskBtn").addEventListener("click", async () => {
    try { const a = await api("POST", "/api/v1/ai/ask", { question: $("aiQuestion").value }); show("aiAskResult", a); }
    catch (e) { show("aiAskResult", "Error: " + e.message); }
  });
  $("aiOptimizeBtn").addEventListener("click", async () => { try { show("aiPortfolioResult", await api("GET", "/api/v1/ai/optimize")); } catch (e) { show("aiPortfolioResult", "Error: " + e.message); } });
  $("aiAttributionBtn").addEventListener("click", async () => { try { show("aiPortfolioResult", await api("GET", "/api/v1/ai/attribution")); } catch (e) { show("aiPortfolioResult", "Error: " + e.message); } });

  /* strategies */
  $("createStrategyBtn").addEventListener("click", async () => {
    try { show("strategyResult", await api("POST", "/api/v1/strategies", { name: $("sname").value, kind: $("skind").value })); toast("Strategy created in research", "ok"); await refreshAll(); }
    catch (e) { show("strategyResult", "Error: " + e.message); }
  });
  $("strategies").addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-backtest]");
    if (!btn) return;
    try { show("strategyResult", await api("POST", `/api/v1/strategies/${btn.dataset.backtest}/backtest`, {})); toast("Backtest run (simulated)", "ok"); await refreshAll(); }
    catch (e) { show("strategyResult", "Error: " + e.message); }
  });

  /* governance */
  const gov = (msg) => { $("govResult").textContent = msg; };
  $("modeBtn").addEventListener("click", async () => { try { await api("POST", "/api/v1/system/mode", { mode: $("modeSel").value }); gov("Mode updated."); toast("Mode updated", "ok"); } catch (e) { gov(e.message); toast(e.message, "error"); } await refreshAll(); });
  $("stopOnBtn").addEventListener("click", async () => { try { await api("POST", "/api/v1/system/emergency-stop", { active: true, reason: $("stopReason").value }); gov("Emergency stop activated."); toast("Emergency stop ACTIVE", "warn"); } catch (e) { gov(e.message); toast(e.message, "error"); } await refreshAll(); });
  $("stopOffBtn").addEventListener("click", async () => { try { await api("POST", "/api/v1/system/emergency-stop", { active: false, reason: "resolved" }); gov("Emergency stop released."); toast("Emergency stop released", "ok"); } catch (e) { gov(e.message); toast(e.message, "error"); } await refreshAll(); });
  $("liveOnBtn").addEventListener("click", async () => { try { await api("POST", "/api/v1/system/live-mode", { enable: true, confirm: $("liveConfirm").value }); gov("Live mode enabled (no live adapter is connected)."); toast("Live mode enabled — no adapter connected", "warn"); } catch (e) { gov(e.message); toast(e.message, "error"); } await refreshAll(); });
  $("liveOffBtn").addEventListener("click", async () => { try { await api("POST", "/api/v1/system/live-mode", { enable: false }); gov("Live mode disabled."); toast("Live mode disabled", "ok"); } catch (e) { gov(e.message); toast(e.message, "error"); } await refreshAll(); });
  $("termsBtn").addEventListener("click", async () => { try { await api("POST", "/api/v1/system/terms", { version: $("termsVer").value, disclosures_acknowledged: $("termsAck").checked }); gov("Terms recorded."); toast("Terms recorded", "ok"); } catch (e) { gov(e.message); toast(e.message, "error"); } await refreshAll(); });

  /* simulator */
  $("yieldBtn").addEventListener("click", async () => {
    try {
      const data = await api("POST", "/api/v1/yield/projection", { principal_minor: parseInt($("yp").value, 10), annual_rate_pct: parseFloat($("yr").value), years: parseFloat($("yy").value), monthly_contribution_minor: parseInt($("yc").value, 10), compounding: "monthly" });
      show("yieldResult", data); toast("Projection ready (estimate, not a guarantee)", "ok");
    } catch (e) { show("yieldResult", "Error: " + e.message); }
  });
  $("backtestBtn").addEventListener("click", async () => {
    try {
      const data = await api("POST", "/api/v1/backtests/dca", { symbol: $("bsym").value, daily_minor: parseInt($("bdaily").value, 10), days: parseInt($("bdays").value, 10), fee_bps: parseInt($("bfee").value, 10) });
      show("backtestResult", data);
    } catch (e) { show("backtestResult", "Error: " + e.message); }
  });

  /* admin */
  $("createUserBtn").addEventListener("click", async () => {
    try { show("userResult", await api("POST", "/api/v1/users", { email: $("uemail").value, password: $("upass").value, role: $("urole").value })); $("upass").value = ""; toast("User created", "ok"); await refreshAll(); }
    catch (e) { show("userResult", "Error: " + e.message); }
  });
  $("mfaEnrollBtn").addEventListener("click", async () => {
    try { const res = await api("POST", "/api/v1/auth/mfa/enroll", {}); $("mfaEnrollBox").classList.remove("hidden"); $("mfaSecret").textContent = res.secret + "\n" + res.otpauth_uri; toast("MFA enrollment started", "ok"); await refreshAll(); }
    catch (e) { show("mfaResult", "Error: " + e.message); }
  });
  $("mfaActivateBtn").addEventListener("click", async () => {
    try { show("mfaResult", await api("POST", "/api/v1/auth/mfa/activate", { totp_code: $("mfaCode").value })); toast("MFA activated", "ok"); await refreshAll(); }
    catch (e) { show("mfaResult", "Error: " + e.message); }
  });
  $("mfaDisableBtn").addEventListener("click", async () => {
    try { show("mfaResult", await api("POST", "/api/v1/auth/mfa/disable", { totp_code: $("mfaCode").value })); toast("MFA disabled", "ok"); await refreshAll(); }
    catch (e) { show("mfaResult", "Error: " + e.message); }
  });

  /* trigger orders */
  $("evalTriggersBtn").addEventListener("click", async () => {
    try { const r = await api("POST", "/api/v1/orders/evaluate-triggers", {}); show("triggerResult", r); toast(`Triggers evaluated · ${r.triggered} triggered · ${r.expired} expired`, "ok"); await refreshAll(); }
    catch (e) { show("triggerResult", "Error: " + e.message); }
  });

  /* analytics */
  const numOrNull = (id) => $(id).value === "" ? null : parseFloat($(id).value);
  $("obBtn").addEventListener("click", async () => { try { show("obResult", await api("GET", `/api/v1/market/orderbook/${encodeURIComponent($("obSym").value)}?depth=8`)); } catch (e) { show("obResult", "Error: " + e.message); } });
  $("bondBtn").addEventListener("click", async () => {
    try {
      const body = { face: parseFloat($("bondFace").value), coupon_rate_pct: parseFloat($("bondCoupon").value), years: parseFloat($("bondYears").value),
        yield_pct: parseFloat($("bondYield").value || "0"), frequency: parseInt($("bondFreq").value, 10), accrued_days: parseInt($("bondAccrued").value || "0", 10) };
      if ($("bondPrice").value) body.price = parseFloat($("bondPrice").value);
      show("bondResult", await api("POST", "/api/v1/analytics/bond", body));
    } catch (e) { show("bondResult", "Error: " + e.message); }
  });
  $("optBtn").addEventListener("click", async () => {
    try {
      const body = { spot: parseFloat($("optSpot").value), strike: parseFloat($("optStrike").value), t_years: parseFloat($("optT").value),
        rate_pct: parseFloat($("optRate").value), vol_pct: parseFloat($("optVol").value), option_type: $("optType").value };
      if ($("optPrice").value) body.market_price = parseFloat($("optPrice").value);
      show("optResult", await api("POST", "/api/v1/analytics/option", body));
    } catch (e) { show("optResult", "Error: " + e.message); }
  });
  $("riskAnaBtn").addEventListener("click", async () => { try { show("riskAnaResult", await api("GET", "/api/v1/analytics/risk")); } catch (e) { show("riskAnaResult", "Error: " + e.message); } });
  $("stressBtn").addEventListener("click", async () => { try { show("stressResult", await api("POST", "/api/v1/analytics/stress", { scenario: $("stressSel").value })); } catch (e) { show("stressResult", "Error: " + e.message); } });
  $("fireBtn").addEventListener("click", async () => {
    try {
      show("fireResult", await api("POST", "/api/v1/analytics/fire", {
        current_minor: parseInt($("fireCurrent").value, 10), monthly_contribution_minor: parseInt($("fireMonthly").value, 10),
        annual_return_pct: parseFloat($("fireReturn").value), annual_spend_minor: parseInt($("fireSpend").value, 10),
        withdrawal_rate_pct: parseFloat($("fireRate").value), inflation_pct: parseFloat($("fireInflation").value) }));
    } catch (e) { show("fireResult", "Error: " + e.message); }
  });
  $("scrBtn").addEventListener("click", async () => {
    try {
      const q = new URLSearchParams();
      [["scrMinMom", "min_momentum_30d"], ["scrMaxVol", "max_vol_pct"], ["scrRsiMin", "rsi_min"], ["scrRsiMax", "rsi_max"]].forEach(([id, key]) => { if ($(id).value !== "") q.set(key, $(id).value); });
      show("scrResult", await api("GET", "/api/v1/analytics/screener?" + q.toString()));
    } catch (e) { show("scrResult", "Error: " + e.message); }
  });
  $("ruleBtn").addEventListener("click", async () => {
    try {
      const r = await api("POST", "/api/v1/alert-rules", { name: $("ruleName").value, kind: $("ruleKind").value,
        symbol: $("ruleKind").value === "drawdown_pct_above" ? "" : $("ruleSymbol").value, threshold: parseFloat($("ruleThreshold").value) });
      show("ruleResult", r); toast("Alert rule created", "ok"); await refreshAll();
    } catch (e) { show("ruleResult", "Error: " + e.message); }
  });
  $("evalRulesBtn").addEventListener("click", async () => {
    try { const r = await api("POST", "/api/v1/alert-rules/evaluate", {}); show("ruleResult", r); toast(`Rules evaluated · ${r.triggered.length} triggered`, r.triggered.length ? "warn" : "ok"); await refreshAll(); }
    catch (e) { show("ruleResult", "Error: " + e.message); }
  });
  $("rulesTable").addEventListener("click", async (ev) => {
    const b = ev.target.closest("[data-rule-del]");
    if (!b) return;
    try { await api("DELETE", `/api/v1/alert-rules/${b.dataset.ruleDel}`); toast("Rule deleted", "ok"); await refreshAll(); }
    catch (e) { toast(e.message, "error"); }
  });
  $("divBtn").addEventListener("click", async () => {
    try {
      const body = { symbol: $("divSym").value, amount_minor: parseInt($("divAmount").value, 10) };
      if ($("divRef").value) body.ref = $("divRef").value;
      const res = await api("POST", "/api/v1/ledger/dividend", body); show("divResult", res); toast("Dividend posted to ledger", "ok"); await refreshAll();
    } catch (e) { show("divResult", "Error: " + e.message); }
  });
  $("exportBtn").addEventListener("click", async () => {
    try {
      const ds = $("exportSel").value;
      const res = await fetch(`/api/v1/reports/export?dataset=${encodeURIComponent(ds)}`, { headers: { Authorization: "Bearer " + S.token } });
      if (!res.ok) throw new Error("export failed (" + res.status + ")");
      const blob = await res.blob(); const url = URL.createObjectURL(blob);
      const a = document.createElement("a"); a.href = url; a.download = `financial-system-${ds}.csv`; document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
      toast("CSV export downloaded", "ok");
    } catch (e) { toast(e.message, "error"); }
  });

  /* v5.1 controls: reports, anomaly, walk-forward, optimiser, curve, providers */
  async function download(path, fallbackName) {
    const res = await fetch(path, { headers: { Authorization: "Bearer " + S.token } });
    if (!res.ok) throw new Error("download failed (" + res.status + ")");
    const blob = await res.blob(); const url = URL.createObjectURL(blob);
    const a = document.createElement("a"); a.href = url; a.download = fallbackName; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }
  $("cgtBtn").addEventListener("click", async () => {
    try { const y = $("cgtYear").value; show("cgtResult", await api("GET", "/api/v1/reports/cgt" + (y ? "?tax_year=" + encodeURIComponent(y) : ""))); }
    catch (e) { show("cgtResult", "Error: " + e.message); }
  });
  $("tearsheetBtn").addEventListener("click", async () => { try { await download("/api/v1/reports/tearsheet.pdf", "financial-system-tearsheet.pdf"); toast("PDF tear sheet downloaded", "ok"); } catch (e) { toast(e.message, "error"); } });
  $("exportTextBtn").addEventListener("click", async () => { try { await download("/api/v1/ledger/export.txt", "financial-system-ledger.txt"); toast("Text ledger downloaded", "ok"); } catch (e) { toast(e.message, "error"); } });
  $("anomBtn").addEventListener("click", async () => {
    try { show("anomResult", await api("POST", "/api/v1/risk/anomaly-check", { amount_minor: parseInt($("anomAmount").value, 10), symbol: $("anomSym").value })); }
    catch (e) { show("anomResult", "Error: " + e.message); }
  });
  $("wfBtn").addEventListener("click", async () => {
    try { show("wfResult", await api("POST", "/api/v1/ai/walk-forward", { strategy: $("wfStrategy").value, symbol: $("wfSymbol").value, days: parseInt($("wfDays").value, 10), folds: 3 })); }
    catch (e) { show("wfResult", "Error: " + e.message); }
  });
  $("sentBtn").addEventListener("click", async () => {
    try { const texts = $("sentText").value.split("\n").map((x) => x.trim()).filter(Boolean); show("sentResult", await api("POST", "/api/v1/ai/sentiment", { texts })); }
    catch (e) { show("sentResult", "Error: " + e.message); }
  });
  $("chainBtn").addEventListener("click", async () => {
    try { show("aiCalcResult", await api("POST", "/api/v1/analytics/option-chain", { spot: parseFloat($("chSpot").value), t_years: parseFloat($("chT").value), rate_pct: parseFloat($("chRate").value), vol_pct: parseFloat($("chVol").value), count: 3 })); }
    catch (e) { show("aiCalcResult", "Error: " + e.message); }
  });
  $("fimcBtn").addEventListener("click", async () => {
    try { show("aiCalcResult", await api("POST", "/api/v1/analytics/fire-montecarlo", { current_minor: parseInt($("fireCurrent").value, 10), monthly_contribution_minor: parseInt($("fireMonthly").value, 10), annual_spend_minor: parseInt($("fireSpend").value, 10), annual_return_pct: parseFloat($("fireReturn").value), withdrawal_rate_pct: parseFloat($("fireRate").value), years: 25, runs: 500, seed: 42 })); }
    catch (e) { show("aiCalcResult", "Error: " + e.message); }
  });
  $("optBtn").addEventListener("click", async () => {
    try { show("optResult", await api("GET", "/api/v1/analytics/optimize?method=" + encodeURIComponent($("optMethod").value))); }
    catch (e) { show("optResult", "Error: " + e.message); }
  });
  $("curveBtn").addEventListener("click", async () => {
    try { let instruments; try { instruments = JSON.parse($("curveInputs").value); } catch (e) { throw new Error("Instruments must be valid JSON"); } show("curveResult", await api("POST", "/api/v1/analytics/yield-curve", { instruments })); }
    catch (e) { show("curveResult", "Error: " + e.message); }
  });
  $("provBtn").addEventListener("click", async () => {
    try { const body = { provider: $("provSel").value }; if ($("provBase").value) body.base_url = $("provBase").value; show("opsResult", await api("PUT", "/api/v1/market/provider", body)); }
    catch (e) { show("opsResult", "Error: " + e.message); }
  });
  $("vaultBtn").addEventListener("click", async () => {
    try { show("opsResult", await api("PUT", "/api/v1/vault/keys/" + encodeURIComponent($("vaultProv").value || "binance"), { api_key: $("vaultKey").value, api_secret: $("vaultSecret").value })); $("vaultKey").value = ""; $("vaultSecret").value = ""; }
    catch (e) { show("opsResult", "Error: " + e.message); }
  });

  if (S.token) {
    enterApp().catch(() => { S.token = ""; sessionStorage.removeItem("fs_token"); $("loginView").classList.remove("hidden"); });
  }
});
