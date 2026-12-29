"""Reproducible linear (logistic) direction model with champion/challenger registry.

Deterministic training: fixed seed, zero-initialised weights, full-batch gradient
descent on chronologically split simulated history. The model predicts the
probability that the next day's close is higher. It is a tiny statistical model
trained on SIMULATED data — not a market prediction service and not advice.
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Dict, List

from ..store_audit import ApiError, audit, iso_now
from .features import FEATURE_NAMES, feature_row

KIND = "logistic_direction_v1"
EPOCHS = 300
LR = 0.05
L2 = 0.01


def _sigmoid(x: float) -> float:
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-x))
    z = math.exp(x)
    return z / (1.0 + z)


def _scaled(vec: List[float]) -> List[float]:
    # simple deterministic scaling to keep gradient descent stable
    return [vec[0] / 20.0, vec[1] / 50.0, vec[2], vec[3] / 10.0, vec[4] / 100.0, 1.0]


def build_dataset(closes: List[float]) -> List[tuple]:
    rows = []
    for i in range(60, len(closes) - 1):  # need 60d history and a next-day label
        x = _scaled(feature_row(closes, i))
        y = 1 if closes[i + 1] > closes[i] else 0
        rows.append((i, x, y))
    return rows


def train_logistic(rows: List[tuple], epochs: int = EPOCHS, lr: float = LR, l2: float = L2) -> List[float]:
    n_features = len(rows[0][1]) if rows else 6
    w = [0.0] * n_features
    for _ in range(epochs):
        grad = [0.0] * n_features
        for _i, x, y in rows:
            p = _sigmoid(sum(wi * xi for wi, xi in zip(w, x)))
            err = p - y
            for j in range(n_features):
                grad[j] += err * x[j]
        n = max(1, len(rows))
        w = [wj - lr * (gj / n + (l2 * wj if j < n_features - 1 else 0.0)) for j, (wj, gj) in enumerate(zip(w, grad))]
    return [round(v, 8) for v in w]


def evaluate(rows: List[tuple], weights: List[float]) -> Dict:
    if not rows:
        return {"accuracy": 0.0, "log_loss": 0.0, "brier": 0.0, "samples": 0, "base_rate": 0.0}
    correct = 0
    ll = 0.0
    brier = 0.0
    ups = 0
    for _i, x, y in rows:
        p = _sigmoid(sum(wi * xi for wi, xi in zip(weights, x)))
        p = min(max(p, 1e-9), 1 - 1e-9)
        pred = 1 if p >= 0.5 else 0
        correct += 1 if pred == y else 0
        ll += -(y * math.log(p) + (1 - y) * math.log(1 - p))
        brier += (p - y) ** 2
        ups += y
    n = len(rows)
    return {"accuracy": round(correct / n, 4), "log_loss": round(ll / n, 4), "brier": round(brier / n, 4),
            "samples": n, "base_rate": round(ups / n, 4)}


def _candles(conn, symbol: str, lookback: int):
    from .features import candles
    return candles(conn, symbol, lookback)


def train_challenger(conn, session: dict, symbol: str, name: str = "", lookback: int = 400, seed: int = 42) -> Dict:
    from ..db import connect  # noqa: F401
    symbol = str(symbol or "").strip().upper()
    row = conn.execute("SELECT symbol FROM instruments WHERE symbol = ?", (symbol,)).fetchone()
    if not row:
        raise ApiError(404, "instrument_not_found", f"instrument '{symbol}' is not registered")
    if isinstance(lookback, bool) or not isinstance(lookback, int) or not (120 <= lookback <= 1000):
        raise ApiError(422, "invalid_lookback", "lookback must be an integer between 120 and 1000 days")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ApiError(422, "invalid_seed", "seed must be an integer")
    cs = _candles(conn, symbol, lookback)
    closes = [float(c["price_minor"]) for c in cs]
    rows = build_dataset(closes)
    if len(rows) < 60:
        raise ApiError(422, "insufficient_history", "not enough simulated history to train; increase lookback")
    split = int(len(rows) * 0.8)
    train_rows, val_rows = rows[:split], rows[split:]
    weights = train_logistic(train_rows)
    train_metrics = evaluate(train_rows, weights)
    val_metrics = evaluate(val_rows, weights)
    data_hash = hashlib.sha256(json.dumps([[r[0], r[2]] for r in rows], separators=(",", ":")).encode()).hexdigest()
    name = str(name or f"{symbol.lower()}-direction").strip()[:60]
    metrics = {"train": train_metrics, "validation": val_metrics, "lookback_days": lookback,
               "simulated": True, "note": "trained on simulated prices; validation is chronological (last 20%)"}
    version = (conn.execute("SELECT COALESCE(MAX(version),0) AS v FROM ai_models WHERE name = ?", (name,)).fetchone()["v"] or 0) + 1
    now = iso_now()
    cur = conn.execute(
        "INSERT INTO ai_models(name, version, kind, features_json, weights_json, metrics_json, seed, data_hash, status, created_by, created_at) "
        "VALUES (?,?,?,?,?,?,?,?,'challenger',?,?)",
        (name, version, KIND, json.dumps(list(FEATURE_NAMES)), json.dumps(weights), json.dumps(metrics, sort_keys=True),
         seed, data_hash, session["email"], now))
    model_id = int(cur.lastrowid)
    conn.execute("INSERT INTO ai_experiments(model_id, kind, symbol, params_json, metrics_json, seed, created_by, created_at) VALUES (?,?,?,?,?,?,?,?)",
                 (model_id, "train_challenger", symbol, json.dumps({"lookback": lookback, "epochs": EPOCHS, "lr": LR, "l2": L2}, sort_keys=True),
                  json.dumps(metrics, sort_keys=True), seed, session["email"], now))
    audit(conn, session["email"], "ai.experiment_created",
          {"model_id": model_id, "name": name, "version": version, "symbol": symbol, "validation_accuracy": val_metrics["accuracy"], "simulated": True})
    champion = conn.execute("SELECT id FROM ai_models WHERE name = ? AND status = 'champion'", (name,)).fetchone()
    promoted = False
    if not champion:
        # bootstrap: the very first model for a name becomes champion so predictions exist;
        # any later challenger requires an explicit administrator promotion.
        _promote_internal(conn, model_id, "ai-engine", reason="first model for this name (bootstrap)")
        promoted = True
    m = get(conn, model_id)
    m["auto_promoted"] = promoted
    return m


def get(conn, model_id: int) -> Dict:
    row = conn.execute("SELECT * FROM ai_models WHERE id = ?", (model_id,)).fetchone()
    if not row:
        raise ApiError(404, "model_not_found", f"model {model_id} does not exist")
    d = dict(row)
    d["features"] = json.loads(d.pop("features_json"))
    d["weights"] = json.loads(d.pop("weights_json"))
    d["metrics"] = json.loads(d.pop("metrics_json"))
    return d


def list_models(conn, status: str | None = None) -> List[Dict]:
    if status:
        rows = conn.execute("SELECT id FROM ai_models WHERE status = ? ORDER BY id DESC", (status,))
    else:
        rows = conn.execute("SELECT id FROM ai_models ORDER BY id DESC")
    return [get(conn, r["id"]) for r in rows]


def champion(conn, name: str | None = None):
    if name:
        row = conn.execute("SELECT id FROM ai_models WHERE name = ? AND status = 'champion' ORDER BY id DESC LIMIT 1", (name,)).fetchone()
    else:
        row = conn.execute("SELECT id FROM ai_models WHERE status = 'champion' ORDER BY id DESC LIMIT 1").fetchone()
    return get(conn, row["id"]) if row else None


def _promote_internal(conn, model_id: int, actor: str, reason: str = "") -> Dict:
    model = get(conn, model_id)
    if model["status"] == "champion":
        return model
    prev = conn.execute("SELECT id FROM ai_models WHERE name = ? AND status = 'champion'", (model["name"],)).fetchone()
    if prev:
        conn.execute("UPDATE ai_models SET status = 'archived' WHERE id = ?", (prev["id"],))
    conn.execute("UPDATE ai_models SET status = 'champion' WHERE id = ?", (model_id,))
    audit(conn, actor, "ai.model_promoted",
          {"model_id": model_id, "name": model["name"], "version": model["version"],
           "previous_champion": prev["id"] if prev else None, "reason": str(reason or "")[:200]})
    return get(conn, model_id)


def promote(conn, session: dict, model_id: int, reason: str = "") -> Dict:
    if not session or session.get("role") != "admin":
        raise ApiError(403, "admin_required", "only an administrator may promote a model to champion")
    return _promote_internal(conn, model_id, session["email"], reason)


def predict(conn, model: Dict | None, features: Dict) -> Dict | None:
    if not model:
        return None
    vec = _scaled([float(features.get("momentum_10d", 0.0)), float(features.get("momentum_30d", 0.0)),
                   float(features.get("rsi14_scaled", 0.0)), float(features.get("sma_gap_pct", 0.0)),
                   float(features.get("vol20_annualised_pct", 0.0))])
    p_up = _sigmoid(sum(w * x for w, x in zip(model["weights"], vec)))
    side = "buy" if p_up >= 0.55 else ("sell" if p_up <= 0.45 else "hold")
    return {"model_id": model["id"], "model_name": model["name"], "version": model["version"],
            "probability_up": round(p_up, 4), "suggested_side": side,
            "confidence": round(abs(p_up - 0.5) * 2.0, 4),
            "note": "statistical estimate from a small linear model on simulated data; not advice"}
