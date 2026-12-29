"""AI Intelligence service — orchestrates the observe → understand → simulate →
learn → recommend → risk-check → (human) approve → execute → monitor loop.

The AI proposes only. Every proposal carries a risk-engine preview and a policy
preview; execution always goes through TradingService (risk → policy gates)
with proposed_by='ai'. The AI cannot change limits, modes or promotion gates.
"""

from __future__ import annotations

import json
from typing import Dict, List

from ..policy import PolicyEngine
from ..risk import RiskEngine
from ..store_audit import ApiError, audit, iso_now
from ..trading import TradingService
from . import backtest, knowledge, models, optimizer, regime, riskforecast
from .features import feature_vector

AI_VERSION = "1.0.0"


class AIIntelligenceService:
    def __init__(self, conn):
        self.conn = conn
        self.risk = RiskEngine(conn)
        self.policy = PolicyEngine(conn)
        self.trading = TradingService(conn)

    # ---------------------------------------------------------------- status
    def status(self) -> Dict:
        champions = models.list_models(self.conn, status="champion")
        exp = self.conn.execute("SELECT COUNT(*) AS c FROM ai_experiments").fetchone()["c"]
        props = self.conn.execute("SELECT COUNT(*) AS c FROM ai_proposals").fetchone()["c"]
        bts = self.conn.execute("SELECT COUNT(*) AS c FROM ai_backtests").fetchone()["c"]
        idx = knowledge.build_index()
        return {
            "ai_version": AI_VERSION,
            "engine": "deterministic stdlib AI Intelligence engine",
            "model_family": models.KIND,
            "champion_models": [{"id": m["id"], "name": m["name"], "version": m["version"],
                                 "validation_accuracy": m["metrics"].get("validation", {}).get("accuracy")} for m in champions],
            "experiments": exp, "proposals": props, "backtests": bts,
            "documents_indexed": idx["n"],
            "capabilities": ["features", "regime", "anomaly", "train_challenger", "champion_challenger", "backtest",
                             "risk_forecast", "allocation_optimiser", "attribution", "retrieval_qa", "proposals"],
            "guardrails": ["AI proposes only", "every proposal risk+policy previewed", "execution requires human approval",
                           "AI cannot change limits/modes/promotion", "LIVE needs admin approval_ref",
                           "no external LLM / no network calls"],
            "price_source": "simulated",
            "disclaimer": "Research and simulation tool on simulated data. Not advice, no guaranteed returns.",
        }

    # --------------------------------------------------------------- analyse
    def analyze(self, symbol: str, days: int = 180) -> Dict:
        symbol = str(symbol or "").strip().upper()
        if not self.conn.execute("SELECT 1 FROM instruments WHERE symbol = ?", (symbol,)).fetchone():
            raise ApiError(404, "instrument_not_found", f"instrument '{symbol}' is not registered")
        feats = feature_vector(self.conn, symbol, days)
        reg = regime.classify(feats)
        forecast = riskforecast.forecast(self.conn, symbol)
        model = models.champion(self.conn)
        prediction = models.predict(self.conn, model, feats)
        return {
            "symbol": symbol, "as_of": feats["as_of"], "features": feats, "regime": reg,
            "risk_forecast": forecast, "prediction": prediction,
            "champion_model": ({"id": model["id"], "name": model["name"], "version": model["version"]} if model else None),
            "price_source": "simulated",
        }

    # ------------------------------------------------------------- proposals
    def _proposal_row(self, row) -> Dict:
        d = dict(row)
        d["citations"] = json.loads(d.pop("citations_json") or "[]")
        d["risk_preview"] = json.loads(d.pop("risk_preview_json") or "{}")
        return d

    def get_proposal(self, pid: int) -> Dict:
        row = self.conn.execute("SELECT * FROM ai_proposals WHERE id = ?", (pid,)).fetchone()
        if not row:
            raise ApiError(404, "proposal_not_found", f"AI proposal {pid} does not exist")
        return self._proposal_row(row)

    def list_proposals(self, limit: int = 50) -> List[Dict]:
        return [self._proposal_row(r) for r in self.conn.execute("SELECT * FROM ai_proposals ORDER BY id DESC LIMIT ?", (limit,))]

    def propose(self, session: dict, symbol: str, side: str | None = None, mode: str = "paper",
                notional_minor: int | None = None, qty: float | None = None) -> Dict:
        symbol = str(symbol or "").strip().upper()
        mode = str(mode or "paper").strip().lower()
        if mode not in ("paper", "live"):
            raise ApiError(422, "invalid_mode", "AI proposals may target paper or live mode (research is read-only)")
        analysis = self.analyze(symbol)
        pred = analysis["prediction"]
        if side is None:
            side = pred["suggested_side"] if pred else "buy"
            if side == "hold":
                side = "buy"  # default research direction when the model has no edge
        side = str(side).strip().lower()
        if side not in ("buy", "sell"):
            raise ApiError(422, "invalid_side", "side must be buy or sell")
        price = analysis["features"]["last_price_minor"]
        if qty is not None:
            if isinstance(qty, bool) or not isinstance(qty, (int, float)) or qty <= 0:
                raise ApiError(422, "invalid_qty", "qty must be a positive number")
            qty = round(float(qty), 8)
        else:
            limit_row = self.conn.execute("SELECT value_minor FROM risk_limits WHERE scope='global' AND key='max_order_notional_minor'").fetchone()
            cap = int(limit_row["value_minor"]) if limit_row else 50000
            if notional_minor is None:
                status = self.risk.risk_status()
                notional = min(cap, max(1000, int(status["equity_minor"] * 0.05)))
            else:
                if isinstance(notional_minor, bool) or not isinstance(notional_minor, int) or notional_minor <= 0:
                    raise ApiError(422, "invalid_notional", "notional_minor must be a positive integer")
                notional = min(int(notional_minor), cap)
            qty = round(notional / max(1, price), 8)

        risk_ok, risk_reasons, risk_metrics = self.risk.evaluate_order({"symbol": symbol, "side": side, "qty": qty}, int(price), actor="ai-engine")
        policy_ok, policy_reason, _ = self.policy.evaluate_order(
            {"mode": mode, "proposed_by": "ai", "approval_ref": f"ai-proposal-{symbol}"}, {"id": session.get("id", 0), "role": session.get("role", "trader")})
        citations = knowledge.search(f"{symbol} {analysis['regime']['label']} risk controls proposal", limit=3)
        citation_refs = [f"{c['doc']} § {c['heading']}" for c in citations]
        confidence = float(pred["confidence"]) if pred else 0.3
        rationale = (
            f"Regime {analysis['regime']['label']}: {'; '.join(analysis['regime']['reasons'][:3])}. "
            f"Risk forecast VaR95 {analysis['risk_forecast']['var95_1d_pct']}% 1d, CVaR95 {analysis['risk_forecast']['cvar95_1d_pct']}%. "
            + (f"Model {pred['model_name']} v{pred['version']} P(up)={pred['probability_up']} suggests {pred['suggested_side']}. "
               if pred else "No champion model trained yet; rule-based regime direction used. ")
            + f"Proposed {side} {qty} {symbol} in {mode} mode for {risk_metrics.get('notional_minor')} minor notional. "
            + "AI proposes only; a human must approve and execution is gated by the deterministic risk and policy engines."
        )[:1000]
        risk_preview = {"approved": risk_ok, "reasons": risk_reasons, "metrics": risk_metrics,
                        "policy_preview": {"approved": policy_ok, "reason": policy_reason}}
        now = iso_now()
        cur = self.conn.execute(
            "INSERT INTO ai_proposals(ts, symbol, side, qty, mode, proposed_by, rationale, regime, confidence, citations_json, risk_preview_json, status, created_by, created_at) "
            "VALUES (?,?,?,?,?,'ai',?,?,?,?,?,'proposed',?,?)",
            (now, symbol, side, qty, mode, rationale, analysis["regime"]["label"], confidence,
             json.dumps(citation_refs), json.dumps(risk_preview, sort_keys=True), session["email"], now))
        pid = int(cur.lastrowid)
        audit(self.conn, "ai-engine", "ai.proposal_created",
              {"proposal_id": pid, "symbol": symbol, "side": side, "qty": qty, "mode": mode,
               "regime": analysis["regime"]["label"], "confidence": confidence,
               "risk_preview_approved": risk_ok, "policy_preview_approved": policy_ok})
        return self.get_proposal(pid)

    def approve(self, session: dict, pid: int) -> Dict:
        if session.get("role") not in ("trader", "admin"):
            raise ApiError(403, "forbidden", "traders or administrators may approve AI proposals")
        p = self.get_proposal(pid)
        if p["status"] != "proposed":
            raise ApiError(409, "not_approvable", f"proposal is {p['status']}")
        self.conn.execute("UPDATE ai_proposals SET status='approved', approved_by=?, approved_at=? WHERE id=?",
                          (session["email"], iso_now(), pid))
        audit(self.conn, session["email"], "ai.proposal_approved", {"proposal_id": pid, "symbol": p["symbol"], "side": p["side"]})
        return self.get_proposal(pid)

    def reject(self, session: dict, pid: int, reason: str = "") -> Dict:
        if session.get("role") not in ("trader", "admin"):
            raise ApiError(403, "forbidden", "traders or administrators may reject AI proposals")
        p = self.get_proposal(pid)
        if p["status"] not in ("proposed", "approved"):
            raise ApiError(409, "not_rejectable", f"proposal is {p['status']}")
        self.conn.execute("UPDATE ai_proposals SET status='rejected', approved_by=?, approved_at=? WHERE id=?",
                          (session["email"], iso_now(), pid))
        audit(self.conn, session["email"], "ai.proposal_rejected", {"proposal_id": pid, "reason": str(reason or "")[:200]})
        return self.get_proposal(pid)

    def execute(self, session: dict, pid: int) -> Dict:
        """Execute an APPROVED proposal. The order is submitted as proposed_by='ai'
        with the human approval reference and passes risk + policy gates."""
        if session.get("role") not in ("trader", "admin"):
            raise ApiError(403, "forbidden", "traders or administrators may execute approved AI proposals")
        p = self.get_proposal(pid)
        if p["status"] != "approved":
            raise ApiError(409, "approval_required", "the AI proposes only: a human must approve the proposal before execution")
        if p["mode"] == "live" and session.get("role") != "admin":
            raise ApiError(403, "admin_required", "live AI proposals may only be executed by an administrator")
        payload = {
            "client_order_id": f"ai-proposal-{pid}",
            "symbol": p["symbol"], "side": p["side"], "qty": p["qty"], "order_type": "market",
            "mode": p["mode"], "proposed_by": "ai", "approval_ref": f"ai-proposal-{pid}-approved-by-{p['approved_by']}",
        }
        order = self.trading.place_order(session, payload)
        good = order.get("status") in ("filled", "accepted")
        self.conn.execute("UPDATE ai_proposals SET status=?, order_id=? WHERE id=?",
                          ("executed" if good else "failed", order.get("id"), pid))
        audit(self.conn, session["email"], "ai.proposal_executed",
              {"proposal_id": pid, "order_id": order.get("id"), "order_status": order.get("status"), "mode": p["mode"]})
        return {"proposal": self.get_proposal(pid), "order": order}

    # ------------------------------------------------------------ experiments
    def train_challenger(self, session: dict, symbol: str, name: str = "", lookback: int = 400, seed: int = 42) -> Dict:
        if session.get("role") not in ("trader", "admin"):
            raise ApiError(403, "forbidden", "traders or administrators may train challenger models")
        return models.train_challenger(self.conn, session, symbol, name=name, lookback=lookback, seed=seed)

    def hypotheses(self) -> List[Dict]:
        """Deterministic 'AI brain' hypothesis set derived from documents + features."""
        return [
            {"name": "trend_following", "rule": "invest while SMA20 > SMA50, else cash", "best_regime": "trend_up"},
            {"name": "mean_reversion", "rule": "enter when last-return z-score <= -1, exit when z >= 0", "best_regime": "sideways"},
            {"name": "dca", "rule": "fixed daily contribution regardless of regime", "best_regime": "any"},
            {"name": "buy_hold", "rule": "fully invested from day one (benchmark)", "best_regime": "any"},
        ]

    def run_backtest(self, session: dict, strategy: str, symbol: str, **kw) -> Dict:
        if session.get("role") not in ("viewer", "trader", "admin"):
            raise ApiError(403, "forbidden", "login required")
        return backtest.run_and_audit(self.conn, session, strategy, symbol, **kw)

    def optimize(self) -> Dict:
        return optimizer.propose(self.conn)

    def attribution(self) -> Dict:
        return riskforecast.realised_attribution(self.conn)

    def ask(self, question: str, limit: int = 5) -> Dict:
        return knowledge.ask(question, limit=limit)

    def research(self, symbol: str) -> Dict:
        symbol = str(symbol or "").strip().upper()
        analysis = self.analyze(symbol)
        passages = knowledge.search(f"{symbol} {analysis['regime']['label']} proposal risk model requirements", limit=4)
        return {
            "symbol": symbol, "analysis": analysis, "hypotheses": self.hypotheses(),
            "citations": [f"{p['doc']} § {p['heading']}" for p in passages],
            "passages": passages,
            "note": "Composed deterministically from features, regime rules, risk forecast and retrieved chat-feed documents. Not advice.",
            "ai_proposes_only": True,
        }
