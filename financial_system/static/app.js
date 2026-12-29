"use strict";
const S = { token: sessionStorage.getItem("fs_token") || "", user: null, instruments: [], strategies: [], state: null };
const el = (id) => document.getElementById(id);
const money = (m) => (m === null || m === undefined) ? "—" : (Number(m) / 100).toFixed(2);
const esc = (s) => String(s === undefined || s === null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function api(method, path, body) {
  const res = await fetch(path, {
    method,
    headers: { "Content-Type": "application/json", ...(S.token ? { Authorization: "Bearer " + S.token } : {}) },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error((data.error && data.error.message) || res.statusText);
    err.code = data.error && data.error.code; err.status = res.status; throw err;
  }
  return data;
}
function show(id, obj) { const n = el(id); n.classList.remove("hide"); n.textContent = typeof obj === "string" ? obj : JSON.stringify(obj, null, 2); }
function badge(n, text, cls) { n.textContent = text; n.className = "badge " + (cls || ""); }
function table(cols, rows) {
  if (!rows.length) return "<p class='small'>No records.</p>";
  return "<table><tr>" + cols.map((c) => `<th>${esc(c[0])}</th>`).join("") + "</tr>" +
    rows.map((r) => "<tr>" + cols.map((c) => `<td>${esc(c[1](r))}</td>`).join("") + "</tr>").join("") + "</table>";
}

// ---------------------------------------------------------------- auth / tabs
el("loginBtn").addEventListener("click", async () => {
  try {
    el("loginError").textContent = "";
    const data = await api("POST", "/api/v1/auth/login", { email: el("email").value, password: el("password").value });
    S.token = data.token; sessionStorage.setItem("fs_token", data.token);
    await enterApp();
  } catch (e) { el("loginError").textContent = e.message; }
});
el("logoutBtn").addEventListener("click", async () => {
  try { await api("POST", "/api/v1/auth/logout", {}); } catch (e) { /* ignore */ }
  S.token = ""; sessionStorage.removeItem("fs_token");
  el("appView").classList.add("hide"); el("loginView").classList.remove("hide");
});
el("tabs").addEventListener("click", (ev) => {
  const btn = ev.target.closest("button[data-tab]");
  if (!btn) return;
  document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("active", b === btn));
  document.querySelectorAll("main .tab").forEach((sec) => sec.classList.toggle("hide", sec.dataset.tab !== btn.dataset.tab));
  refreshAll();
});

async function enterApp() {
  S.user = await api("GET", "/api/v1/me");
  el("bUser").textContent = S.user.email + " (" + S.user.role + ")";
  el("loginView").classList.add("hide"); el("appView").classList.remove("hide");
  const inst = await api("GET", "/api/v1/instruments");
  S.instruments = inst.instruments;
  const opts = S.instruments.filter((i) => i.asset_class !== "cash").map((i) => `<option value="${esc(i.symbol)}">${esc(i.symbol)} — ${esc(i.name)}</option>`).join("");
  el("osym").innerHTML = opts; el("bsym").innerHTML = opts; el("psym").innerHTML = opts;
  ["aisym", "aipsym", "aitrainsym", "aibtsym"].forEach((id) => { if (el(id)) el(id).innerHTML = opts; });
  await refreshAll();
}
if (S.token) enterApp().catch(() => { S.token = ""; el("loginView").classList.remove("hide"); });

// ---------------------------------------------------------------- refresh
async function refreshAll() {
  try {
    const active = (document.querySelector("#tabs button.active") || {}).dataset ? document.querySelector("#tabs button.active").dataset.tab : "dashboard";
    const reqs = [api("GET", "/api/v1/health"), api("GET", "/api/v1/ready"), api("GET", "/api/v1/system/state"),
      api("GET", "/api/v1/portfolio"), api("GET", "/api/v1/risk/status"), api("GET", "/api/v1/risk/limits"),
      api("GET", "/api/v1/accounts"), api("GET", "/api/v1/reports/trial-balance"), api("GET", "/api/v1/reports/balance-sheet"),
      api("GET", "/api/v1/orders"), api("GET", "/api/v1/alerts?limit=30"), api("GET", "/api/v1/strategies"),
      api("GET", "/api/v1/backtests"), api("GET", "/api/v1/journal-entries"), api("GET", "/api/v1/audit/verify"),
      api("GET", "/api/v1/audit?limit=15")];
    if (S.user && S.user.role === "admin") reqs.push(api("GET", "/api/v1/users")); else reqs.push(Promise.resolve({ users: [] }));
    reqs.push(api("GET", "/api/v1/ai/proposals").catch(() => ({ proposals: [] })));
    reqs.push(api("GET", "/api/v1/ai/models").catch(() => ({ models: [] })));
    const [health, ready, state, portfolio, risk, limits, accounts, trial, bs, orders, alerts, strategies, backtests, entries, auditV, audit, users, aiProps, aiMods] = await Promise.all(reqs);
    S.state = state; S.strategies = strategies.strategies;
    badge(el("bMode"), "mode: " + state.mode, state.mode === "live" ? "danger" : "ok");
    badge(el("bLive"), "live: " + (state.live_enabled ? "ENABLED" : "disabled"), state.live_enabled ? "warn" : "ok");
    badge(el("bStop"), "emergency stop: " + (state.emergency_stop ? "ACTIVE" : "off"), state.emergency_stop ? "danger" : "ok");
    const unack = alerts.alerts.filter((a) => !a.acknowledged).length;
    badge(el("bAlerts"), "alerts: " + unack, unack ? "warn" : "ok");

    el("healthPanel").innerHTML = `
      <div class="row"><span>Service</span><span>${esc(health.status)} · v${esc(health.version)}</span></div>
      <div class="row"><span>Database</span><span>${health.database ? "ok" : "down"}</span></div>
      <div class="row"><span>Migrations</span><span class="mono">${esc(ready.migrations.join(", "))}</span></div>
      <div class="row"><span>Live adapter</span><span>${esc(health.live_adapter)}</span></div>
      <div class="row"><span>Market data</span><span>${health.simulated_data ? "simulated" : "live"}</span></div>`;

    el("portfolio").innerHTML = `
      <div class="row"><span>Equity</span><b>${money(portfolio.equity_minor)} ${esc(portfolio.base_currency)}</b></div>
      <div class="row"><span>Cash</span><span>${money(portfolio.cash_minor)}</span></div>
      <div class="row"><span>Positions value</span><span>${money(portfolio.positions_value_minor)}</span></div>
      <div class="row"><span>Unrealised P&amp;L (simulated)</span><span>${money(portfolio.unrealised_pnl_minor)}</span></div>
      <div class="row"><span>Realised P&amp;L</span><span>${money(portfolio.realised_pnl_minor)}</span></div>` +
      table([["Symbol", (p) => p.symbol], ["Qty", (p) => p.qty], ["Avg cost", (p) => money(p.avg_cost_minor)],
             ["Value", (p) => money(p.value_minor)], ["Unrealised", (p) => money(p.unrealised_pnl_minor)]], portfolio.positions) +
      `<p class="small">Valuation uses the simulated price provider — not live market data.</p>`;

    el("accounts").innerHTML = table([["Code", (a) => a.code], ["Name", (a) => a.name], ["Type", (a) => a.type],
      ["Ccy", (a) => a.currency], ["Balance", (a) => a.currency === "GBP" ? money(a.balance_minor) : a.balance_minor]], accounts.accounts);
    el("trial").innerHTML = table([["Currency", (c) => c.currency], ["Debits", (c) => c.debits], ["Credits", (c) => c.credits],
      ["Balanced", (c) => c.balanced ? "✔" : "✘"]], trial.currencies) + `<p class="small">Balanced: ${trial.balanced}</p>`;
    el("balanceSheet").innerHTML = table([["Ccy", (c) => c.currency], ["Assets", (c) => money(c.assets_minor)],
      ["Liabilities", (c) => money(c.liabilities_minor)], ["Equity", (c) => money(c.equity_minor)],
      ["Retained", (c) => money(c.retained_earnings_minor)], ["OK", (c) => c.balanced ? "✔" : "✘"]], bs.currencies);

    el("risk").innerHTML = `
      <div class="row"><span>Equity</span><span>${money(risk.equity_minor)}</span></div>
      <div class="row"><span>Peak equity</span><span>${money(risk.peak_equity_minor)}</span></div>
      <div class="row"><span>Drawdown</span><span>${risk.drawdown_pct}%</span></div>
      <div class="row"><span>Realised P&amp;L today</span><span>${money(risk.realised_pnl_today_minor)}</span></div>
      <div class="row"><span>Open orders</span><span>${risk.open_orders}</span></div>
      <div class="row"><span>Emergency stop</span><span>${risk.emergency_stop ? "ACTIVE" : "off"}</span></div>`;
    el("breakerPanel").innerHTML = `<div class="row"><span>Circuit breaker</span><b style="color:${risk.circuit_breaker ? "#fecaca" : "#86efac"}">${risk.circuit_breaker ? "TRIPPED — " + esc(risk.circuit_breaker_reason) : "not tripped"}</b></div>`;
    el("mfaStatus").textContent = S.user.mfa_enabled ? "MFA is enabled on your account." : (S.user.mfa_pending ? "MFA enrollment pending activation." : "MFA is not enabled.");
    el("limits").innerHTML = table([["Scope", (l) => l.scope], ["Key", (l) => l.key], ["Value", (l) => l.value_minor],
      ["Updated by", (l) => l.updated_by], ["At", (l) => l.updated_at]], limits.limits);
    el("alerts").innerHTML = table([["#", (a) => a.id], ["Severity", (a) => a.severity], ["Code", (a) => a.code],
      ["Message", (a) => a.message], ["Ack", (a) => a.acknowledged ? "yes" : "no"]], alerts.alerts);

    el("orders").innerHTML = table([["#", (o) => o.id], ["Symbol", (o) => o.symbol], ["Side", (o) => o.side],
      ["Qty", (o) => o.qty], ["Mode", (o) => o.mode], ["By", (o) => o.proposed_by], ["Status", (o) => o.status],
      ["Reason", (o) => (o.reason || "").slice(0, 70)]], orders.orders);
    el("instruments").innerHTML = table([["Symbol", (i) => i.symbol], ["Name", (i) => i.name],
      ["Class", (i) => i.asset_class], ["Engine", (i) => i.engine], ["Base price (minor)", (i) => i.base_price_minor]], S.instruments);

    el("entries").innerHTML = table([["#", (e) => e.id], ["Ref", (e) => e.ref], ["Description", (e) => e.description],
      ["Status", (e) => e.status], ["At", (e) => e.created_at]], entries.entries);

    el("strategies").innerHTML = strategies.strategies.length ? strategies.strategies.map((st) =>
      `<div class="card" style="margin-bottom:8px"><b>${esc(st.name)}</b> <span class="pill">${esc(st.kind)}</span><span class="pill">${esc(st.status)}</span>
       <div class="small">${esc(JSON.stringify(st.params))}</div>
       <div style="margin-top:6px">${st.stages.map((g) => `<span class="pill">${esc(g.stage)}: ${g.completed ? "✔" : "—"}</span>`).join("")}</div>
       ${st.kind !== "manual" ? `<button class="secondary" data-backtest="${st.id}" style="margin-top:6px">Run backtest</button>` : ""}</div>`).join("") : "<p class='small'>No strategies yet.</p>";
    el("backtests").innerHTML = table([["#", (b) => b.id], ["Strategy", (b) => b.strategy_id], ["Symbol", (b) => b.symbol],
      ["Invested", (b) => b.metrics.invested_minor], ["Final", (b) => b.metrics.final_value_minor],
      ["Return %", (b) => b.metrics.total_return_pct], ["Max DD %", (b) => b.metrics.max_drawdown_pct],
      ["Simulated", (b) => b.metrics.simulated ? "yes" : "no"]], backtests.backtests);

    el("auditVerify").innerHTML = `<div class="row"><span>Audit chain</span><b style="color:${auditV.valid ? "#86efac" : "#fecaca"}">${auditV.valid ? "valid" : "TAMPERED"} (${auditV.records_checked} records)</b></div>`;
    el("audit").innerHTML = table([["#", (a) => a.id], ["Time", (a) => a.ts], ["Actor", (a) => a.actor], ["Action", (a) => a.action]], audit.audit);

    el("sysState").innerHTML = `
      <div class="row"><span>Mode</span><b>${esc(state.mode)}</b></div>
      <div class="row"><span>Live enabled</span><span>${state.live_enabled ? "YES" : "no"}</span></div>
      <div class="row"><span>Emergency stop</span><span>${state.emergency_stop ? "ACTIVE — " + esc(state.halted_reason) : "off"}</span></div>
      <div class="row"><span>Terms version</span><span>${esc(state.terms_version)}</span></div>
      <div class="row"><span>Promotion complete</span><span>${state.promotion_complete ? "yes" : "no"}</span></div>`;
    el("gates").innerHTML = state.promotion_gates.map((g) =>
      `<div class="row"><span>${esc(g.stage)}</span><span>${g.completed ? "✔ complete" : "— pending"}</span></div>`).join("");

    el("users").innerHTML = S.user.role === "admin" ? table([["#", (u) => u.id], ["Email", (u) => u.email], ["Role", (u) => u.role],
      ["Disabled", (u) => u.disabled ? "yes" : "no"]], users.users) : "<p class='small'>Administrator role required.</p>";

    el("aiProposals").innerHTML = aiProps.proposals.length ? table([["#", (p) => p.id], ["Symbol", (p) => p.symbol], ["Side", (p) => p.side],
      ["Qty", (p) => p.qty], ["Mode", (p) => p.mode], ["Regime", (p) => p.regime], ["Conf", (p) => p.confidence],
      ["Status", (p) => p.status], ["Order", (p) => p.order_id || "—"], ["Actions", (p) => {
        let b = "";
        if (p.status === "proposed") b += `<button class="secondary" data-ai="approve" data-id="${p.id}">Approve</button> <button class="secondary" data-ai="reject" data-id="${p.id}">Reject</button> `;
        if (p.status === "approved") b += `<button data-ai="execute" data-id="${p.id}">Execute</button> `;
        if (p.rationale) b += `<span class="small" title="${esc(p.rationale)}">ℹ rationale</span>`;
        return b;
      }]], aiProps.proposals) : "<p class='small'>No AI proposals yet.</p>";
    el("aiModels").innerHTML = aiMods.models.length ? table([["#", (m) => m.id], ["Name", (m) => m.name], ["v", (m) => m.version],
      ["Kind", (m) => m.kind], ["Status", (m) => m.status], ["Val accuracy", (m) => m.metrics.validation.accuracy],
      ["Seed", (m) => m.seed], ["Data hash", (m) => (m.data_hash || "").slice(0, 10)], ["Actions", (m) =>
        (m.status === "challenger" && S.user.role === "admin") ? `<button class="secondary" data-ai-promote="${m.id}">Promote</button>` : ""]], aiMods.models) : "<p class='small'>No models trained yet.</p>";

    if (active === "admin") {
      const m = await api("GET", "/api/v1/metrics");
      el("metrics").textContent = JSON.stringify(m, null, 2);
    }
  } catch (e) {
    if (e.status === 401) { S.token = ""; sessionStorage.removeItem("fs_token"); el("appView").classList.add("hide"); el("loginView").classList.remove("hide"); }
    else console.error(e);
  }
}

// ---------------------------------------------------------------- ledger
el("postEntryBtn").addEventListener("click", async () => {
  try {
    let lines; try { lines = JSON.parse(el("jlines").value); } catch (e) { throw new Error("Lines must be valid JSON"); }
    const entry = await api("POST", "/api/v1/journal-entries", { ref: el("jref").value || "ui-" + Date.now(), description: el("jdesc").value || "Manual journal entry", lines });
    show("entryResult", entry); await refreshAll();
  } catch (e) { show("entryResult", "Error: " + e.message); }
});
el("reconBtn").addEventListener("click", async () => {
  try {
    let lines; try { lines = JSON.parse(el("rlines").value); } catch (e) { throw new Error("Statement lines must be valid JSON"); }
    const report = await api("POST", "/api/v1/reconciliation", { statement_ref: el("rref").value || "statement-" + Date.now(), lines });
    show("reconResult", report); await refreshAll();
  } catch (e) { show("reconResult", "Error: " + e.message); }
});

// ---------------------------------------------------------------- trading
el("placeOrderBtn").addEventListener("click", async () => {
  try {
    const body = { client_order_id: el("oid").value || "ui-" + Date.now(), symbol: el("osym").value, side: el("oside").value,
      qty: parseFloat(el("oqty").value), order_type: el("otype").value, mode: el("omode").value, proposed_by: el("oby").value };
    if (body.order_type === "limit") body.limit_price_minor = parseInt(el("olimit").value, 10);
    const order = await api("POST", "/api/v1/orders", body);
    show("orderResult", order); await refreshAll();
  } catch (e) { show("orderResult", "Error: " + e.message); }
});
el("limitBtn").addEventListener("click", async () => {
  try {
    const res = await api("PUT", "/api/v1/risk/limits", { scope: el("lscope").value, key: el("lkey").value, value_minor: parseInt(el("lval").value, 10) });
    show("limitResult", res); await refreshAll();
  } catch (e) { show("limitResult", "Error: " + e.message); }
});

// ---------------------------------------------------------------- strategies
el("createStrategyBtn").addEventListener("click", async () => {
  try {
    const st = await api("POST", "/api/v1/strategies", { name: el("sname").value, kind: el("skind").value });
    show("strategyResult", st); await refreshAll();
  } catch (e) { show("strategyResult", "Error: " + e.message); }
});
el("strategies").addEventListener("click", async (ev) => {
  const btn = ev.target.closest("button[data-backtest]");
  if (!btn) return;
  try {
    const res = await api("POST", `/api/v1/strategies/${btn.dataset.backtest}/backtest`, {});
    show("strategyResult", res); await refreshAll();
  } catch (e) { show("strategyResult", "Error: " + e.message); }
});

// ---------------------------------------------------------------- governance
el("qaRefresh").addEventListener("click", () => refreshAll());
el("qaStop").addEventListener("click", async () => { try { await api("POST", "/api/v1/system/emergency-stop", { active: true, reason: "dashboard quick stop" }); await refreshAll(); } catch (e) { await refreshAll(); } });
el("modeBtn").addEventListener("click", async () => { try { await api("POST", "/api/v1/system/mode", { mode: el("modeSel").value }); el("govResult").textContent = "Mode updated."; } catch (e) { el("govResult").textContent = e.message; } await refreshAll(); });
el("stopOnBtn").addEventListener("click", async () => { try { await api("POST", "/api/v1/system/emergency-stop", { active: true, reason: el("stopReason").value }); el("govResult").textContent = "Emergency stop activated."; } catch (e) { el("govResult").textContent = e.message; } await refreshAll(); });
el("stopOffBtn").addEventListener("click", async () => { try { await api("POST", "/api/v1/system/emergency-stop", { active: false, reason: "resolved" }); el("govResult").textContent = "Emergency stop released."; } catch (e) { el("govResult").textContent = e.message; } await refreshAll(); });
el("liveOnBtn").addEventListener("click", async () => { try { await api("POST", "/api/v1/system/live-mode", { enable: true, confirm: el("liveConfirm").value }); el("govResult").textContent = "Live mode enabled (no live adapter is connected)."; } catch (e) { el("govResult").textContent = e.message; } await refreshAll(); });
el("liveOffBtn").addEventListener("click", async () => { try { await api("POST", "/api/v1/system/live-mode", { enable: false }); el("govResult").textContent = "Live mode disabled."; } catch (e) { el("govResult").textContent = e.message; } await refreshAll(); });
el("termsBtn").addEventListener("click", async () => { try { await api("POST", "/api/v1/system/terms", { version: el("termsVer").value, disclosures_acknowledged: el("termsAck").checked }); el("govResult").textContent = "Terms recorded."; } catch (e) { el("govResult").textContent = e.message; } await refreshAll(); });

// ---------------------------------------------------------------- simulator
el("yieldBtn").addEventListener("click", async () => {
  try {
    const data = await api("POST", "/api/v1/yield/projection", { principal_minor: parseInt(el("yp").value, 10), annual_rate_pct: parseFloat(el("yr").value), years: parseFloat(el("yy").value), monthly_contribution_minor: parseInt(el("yc").value, 10), compounding: "monthly" });
    show("yieldResult", data);
  } catch (e) { show("yieldResult", "Error: " + e.message); }
});
el("backtestBtn").addEventListener("click", async () => {
  try {
    const data = await api("POST", "/api/v1/backtests/dca", { symbol: el("bsym").value, daily_minor: parseInt(el("bdaily").value, 10), days: parseInt(el("bdays").value, 10), fee_bps: parseInt(el("bfee").value, 10) });
    show("backtestResult", data);
  } catch (e) { show("backtestResult", "Error: " + e.message); }
});

// ---------------------------------------------------------------- admin
el("createUserBtn").addEventListener("click", async () => {
  try {
    const u = await api("POST", "/api/v1/users", { email: el("uemail").value, password: el("upass").value, role: el("urole").value });
    show("userResult", u); el("upass").value = ""; await refreshAll();
  } catch (e) { show("userResult", "Error: " + e.message); }
});

// ---------------------------------------------------------------- protections / breaker / mfa
el("protectBtn").addEventListener("click", async () => {
  try {
    const body = {};
    if (el("psl").value) body.stop_loss_minor = parseInt(el("psl").value, 10);
    if (el("ptp").value) body.take_profit_minor = parseInt(el("ptp").value, 10);
    const res = await api("PUT", `/api/v1/positions/${encodeURIComponent(el("psym").value)}/protection`, body);
    show("protectResult", res); await refreshAll();
  } catch (e) { show("protectResult", "Error: " + e.message); }
});
el("evalProtectBtn").addEventListener("click", async () => {
  try { show("protectResult", await api("POST", "/api/v1/risk/protections/evaluate", {})); await refreshAll(); }
  catch (e) { show("protectResult", "Error: " + e.message); }
});
el("cbResetBtn").addEventListener("click", async () => {
  try { show("cbResult", await api("POST", "/api/v1/risk/circuit-breaker/reset", { reason: el("cbReason").value })); await refreshAll(); }
  catch (e) { show("cbResult", "Error: " + e.message); }
});
el("mfaEnrollBtn").addEventListener("click", async () => {
  try {
    const res = await api("POST", "/api/v1/auth/mfa/enroll", {});
    el("mfaEnrollBox").classList.remove("hide");
    el("mfaSecret").textContent = res.secret + "\n" + res.otpauth_uri;
    await refreshAll();
  } catch (e) { show("mfaResult", "Error: " + e.message); }
});
el("mfaActivateBtn").addEventListener("click", async () => {
  try { show("mfaResult", await api("POST", "/api/v1/auth/mfa/activate", { totp_code: el("mfaCode").value })); await refreshAll(); }
  catch (e) { show("mfaResult", "Error: " + e.message); }
});
el("mfaDisableBtn").addEventListener("click", async () => {
  try { show("mfaResult", await api("POST", "/api/v1/auth/mfa/disable", { totp_code: el("mfaCode").value })); await refreshAll(); }
  catch (e) { show("mfaResult", "Error: " + e.message); }
});

// ---------------------------------------------------------------- AI Intelligence
el("aiAnalyzeBtn").addEventListener("click", async () => {
  try { show("aiAnalysis", await api("GET", `/api/v1/ai/analyze/${encodeURIComponent(el("aisym").value)}`)); }
  catch (e) { show("aiAnalysis", "Error: " + e.message); }
});
el("aiProposeBtn").addEventListener("click", async () => {
  try {
    const body = { symbol: el("aipsym").value, mode: el("aipmode").value };
    if (el("aipside").value) body.side = el("aipside").value;
    if (el("aipnotional").value) body.notional_minor = parseInt(el("aipnotional").value, 10);
    show("aiProposalResult", await api("POST", "/api/v1/ai/proposals", body)); await refreshAll();
  } catch (e) { show("aiProposalResult", "Error: " + e.message); }
});
el("aiTrainBtn").addEventListener("click", async () => {
  try {
    show("aiTrainResult", await api("POST", "/api/v1/ai/experiments", { symbol: el("aitrainsym").value,
      name: el("aitrainname").value, lookback: parseInt(el("aitrainlookback").value, 10), seed: parseInt(el("aitrainseed").value, 10) }));
    await refreshAll();
  } catch (e) { show("aiTrainResult", "Error: " + e.message); }
});
el("aiBacktestBtn").addEventListener("click", async () => {
  try {
    show("aiBacktestResult", await api("POST", "/api/v1/ai/backtests", { strategy: el("aibtstrategy").value,
      symbol: el("aibtsym").value, days: parseInt(el("aibtdays").value, 10), fee_bps: parseInt(el("aibtfee").value, 10) }));
  } catch (e) { show("aiBacktestResult", "Error: " + e.message); }
});
el("aiProposals").addEventListener("click", async (ev) => {
  const btn = ev.target.closest("button[data-ai]");
  if (!btn) return;
  try {
    const res = await api("POST", `/api/v1/ai/proposals/${btn.dataset.id}/${btn.dataset.ai}`, {});
    show("aiProposalResult", res); await refreshAll();
  } catch (e) { show("aiProposalResult", "Error: " + e.message); }
});
el("aiModels").addEventListener("click", async (ev) => {
  const btn = ev.target.closest("button[data-ai-promote]");
  if (!btn) return;
  try { show("aiTrainResult", await api("POST", `/api/v1/ai/models/${btn.dataset.aiPromote}/promote`, { reason: "dashboard" })); await refreshAll(); }
  catch (e) { show("aiTrainResult", "Error: " + e.message); }
});
el("aiAskBtn").addEventListener("click", async () => {
  try { show("aiAskResult", await api("POST", "/api/v1/ai/ask", { question: el("aiQuestion").value })); }
  catch (e) { show("aiAskResult", "Error: " + e.message); }
});
el("aiOptimizeBtn").addEventListener("click", async () => {
  try { show("aiPortfolioResult", await api("GET", "/api/v1/ai/optimize")); } catch (e) { show("aiPortfolioResult", "Error: " + e.message); }
});
el("aiAttributionBtn").addEventListener("click", async () => {
  try { show("aiPortfolioResult", await api("GET", "/api/v1/ai/attribution")); } catch (e) { show("aiPortfolioResult", "Error: " + e.message); }
});
