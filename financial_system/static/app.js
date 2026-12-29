"use strict";
/* =====================================================================
   Financial System Build — 2026/2027 interface controller
   No dependencies. All network calls are same-origin /api/v1 JSON.
   ===================================================================== */

const S = {
  token: sessionStorage.getItem("fs_token") || "",
  user: null, instruments: [], state: null, portfolio: null,
  candles: [], marketSymbol: "BTC", activeTab: "dashboard",
};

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
const chartState = { market: null, allocation: null };
function prepCanvas(canvas, cssH) {
  const dpr = Math.max(1, window.devicePixelRatio || 1);
  const w = canvas.clientWidth || canvas.parentElement.clientWidth || 320;
  const h = cssH || canvas.clientHeight || 200;
  canvas.width = Math.floor(w * dpr); canvas.height = Math.floor(h * dpr);
  canvas.style.height = h + "px";
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, w, h };
}
function cssVar(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#7c8cff"; }
function drawMarketChart() {
  const canvas = $("marketChart");
  if (!canvas || !S.candles.length || S.activeTab !== "dashboard") return;
  const { ctx, w, h } = prepCanvas(canvas, 220);
  const vals = S.candles.map((c) => Number(c.price_minor));
  const min = Math.min(...vals), max = Math.max(...vals), span = (max - min) || 1;
  const pad = { l: 8, r: 8, t: 14, b: 22 };
  const x = (i) => pad.l + (i / Math.max(1, vals.length - 1)) * (w - pad.l - pad.r);
  const y = (v) => pad.t + (1 - (v - min) / span) * (h - pad.t - pad.b);
  ctx.clearRect(0, 0, w, h);
  const accent = cssVar("--accent"), accent2 = cssVar("--accent-2");
  // grid
  ctx.strokeStyle = cssVar("--border"); ctx.lineWidth = 1;
  for (let g = 0; g < 4; g++) { const gy = pad.t + (g / 3) * (h - pad.t - pad.b); ctx.beginPath(); ctx.moveTo(pad.l, gy); ctx.lineTo(w - pad.r, gy); ctx.stroke(); }
  // area
  const grad = ctx.createLinearGradient(0, pad.t, 0, h - pad.b);
  grad.addColorStop(0, accent + "66"); grad.addColorStop(1, accent + "00");
  ctx.beginPath(); ctx.moveTo(x(0), y(vals[0]));
  vals.forEach((v, i) => ctx.lineTo(x(i), y(v)));
  ctx.lineTo(x(vals.length - 1), h - pad.b); ctx.lineTo(x(0), h - pad.b); ctx.closePath();
  ctx.fillStyle = grad; ctx.fill();
  // line
  const line = ctx.createLinearGradient(0, 0, w, 0); line.addColorStop(0, accent); line.addColorStop(1, accent2);
  ctx.beginPath(); vals.forEach((v, i) => i ? ctx.lineTo(x(i), y(v)) : ctx.moveTo(x(i), y(v)));
  ctx.strokeStyle = line; ctx.lineWidth = 2; ctx.lineJoin = "round"; ctx.stroke();
  // last point
  ctx.beginPath(); ctx.arc(x(vals.length - 1), y(vals[vals.length - 1]), 4, 0, Math.PI * 2); ctx.fillStyle = accent2; ctx.fill();
  // labels
  ctx.fillStyle = cssVar("--muted"); ctx.font = "11px " + cssVar("--font");
  ctx.fillText(money(vals[vals.length - 1]), w - 90, pad.t + 8);
  ctx.fillText(S.candles[0].date.slice(5), pad.l, h - 6);
  const lastDate = S.candles[S.candles.length - 1].date.slice(5);
  ctx.fillText(lastDate, w - ctx.measureText(lastDate).width - 8, h - 6);
}
function drawAllocation() {
  const canvas = $("allocationChart");
  if (!canvas || !S.portfolio || S.activeTab !== "dashboard") return;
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
function redrawCharts() {
  if (S.activeTab === "dashboard") { drawMarketChart(); drawAllocation(); }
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
    ];
    const [health, ready, state, portfolio, risk, limits, accounts, trial, bs, orders, alerts, strategies,
      backtests, entries, auditV, audit, aiProps, aiMods, users] = await Promise.all(reqs);
    S.state = state; S.portfolio = portfolio;

    /* header status */
    badge($("bMode"), "mode: " + state.mode, state.mode === "live" ? "danger" : "ok");
    badge($("bLive"), "live: " + (state.live_enabled ? "ENABLED" : "disabled"), state.live_enabled ? "warn" : "ok");
    badge($("bStop"), "stop: " + (state.emergency_stop ? "ACTIVE" : "off"), state.emergency_stop ? "danger" : "ok");
    const unack = alerts.alerts.filter((a) => !a.acknowledged).length;
    badge($("bAlerts"), "alerts: " + unack, unack ? "warn" : "ok");
    $("bUser").textContent = S.user.email + " · " + S.user.role;

    /* dashboard */
    const equity = Number(portfolio.equity_minor) || 0;
    const upnl = Number(portfolio.unrealised_pnl_minor) || 0;
    const rpnl = Number(portfolio.realised_pnl_minor) || 0;
    setSection("portfolio", `<div class="stat-grid">
      ${stat("Equity", esc(money(equity)) + " " + esc(portfolio.base_currency), "simulated valuation")}
      ${stat("Cash", esc(money(portfolio.cash_minor)), "ledger account 1000")}
      ${stat("Positions", esc(money(portfolio.positions_value_minor)), (portfolio.positions || []).length + " open")}
      ${stat("Unrealised P&L", esc(money(upnl)), "vs average cost", upnl >= 0 ? "pos" : "neg")}
      ${stat("Realised P&L", esc(money(rpnl)), "ledger income − expense", rpnl >= 0 ? "pos" : "neg")}
      ${stat("Drawdown", num(risk.drawdown_pct, 2) + "%", "peak " + money(risk.peak_equity_minor), risk.circuit_breaker ? "neg" : "")}
    </div>`);
    $("healthPanel").innerHTML =
      rowLine("Service", esc(health.status) + " · v" + esc(health.version)) +
      rowLine("Database", health.database ? "ok" : "down") +
      rowLine("Migrations", `<span class="mono">${esc(ready.migrations.join(", "))}</span>`) +
      rowLine("Live adapter", esc(health.live_adapter)) +
      rowLine("Market data", health.simulated_data ? "simulated" : "live");
    if ($("marketSym") && !$("marketSym").options.length && S.instruments.length) {
      $("marketSym").innerHTML = S.instruments.filter((i) => i.asset_class !== "cash").map((i) => `<option value="${esc(i.symbol)}">${esc(i.symbol)} — ${esc(i.name)}</option>`).join("");
      $("marketSym").value = S.marketSymbol;
    }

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

    /* charts + metrics */
    if (S.activeTab === "dashboard") {
      await loadCandles(S.marketSymbol);
      drawAllocation();
    }
    if (S.activeTab === "admin") {
      try { $("metrics").textContent = JSON.stringify(await api("GET", "/api/v1/metrics"), null, 2); } catch (e) { /* ignore */ }
    }
  } catch (e) {
    if (e.status === 401) logoutLocal();
    else toast(e.message || "Refresh failed", "error");
  }
}
async function loadCandles(symbol) {
  try {
    const res = await api("GET", `/api/v1/prices/${encodeURIComponent(symbol)}/candles?days=90`);
    S.candles = res.candles || [];
    S.marketSymbol = symbol;
    if ($("pageSub") && S.activeTab === "dashboard") $("pageSub").textContent = `Market pulse: ${symbol} (simulated) · ${S.candles.length} daily candles`;
    drawMarketChart();
  } catch (e) { /* leave previous chart */ }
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
  ["osym", "bsym", "psym", "aisym", "aipsym", "aitrainsym", "aibtsym", "marketSym"].forEach((id) => { if ($(id)) $(id).innerHTML = opts; });
  if ($("marketSym")) { S.marketSymbol = (S.instruments.find((i) => i.symbol === "BTC") || { symbol: "BTC" }).symbol; $("marketSym").value = S.marketSymbol; }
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
  $("marketSym").addEventListener("change", (ev) => loadCandles(ev.target.value));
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
        qty: parseFloat($("oqty").value), order_type: $("otype").value, mode: $("omode").value, proposed_by: $("oby").value };
      if (body.order_type === "limit") body.limit_price_minor = parseInt($("olimit").value, 10);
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

  if (S.token) {
    enterApp().catch(() => { S.token = ""; sessionStorage.removeItem("fs_token"); $("loginView").classList.remove("hidden"); });
  }
});
