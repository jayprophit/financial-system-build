"""Financial reports derived from ledger balances."""

from __future__ import annotations

from .ledger import LedgerService
from .store_audit import iso_now


def balance_sheet(conn) -> dict:
    ledger = LedgerService(conn)
    rows = ledger.balances()
    by_type = {}
    for r in rows:
        t = by_type.setdefault(r["type"], {})
        t[r["currency"]] = t.get(r["currency"], 0) + r["balance_minor"]
    assets = by_type.get("asset", {})
    liabilities = by_type.get("liability", {})
    equity = by_type.get("equity", {})
    income = by_type.get("income", {})
    expense = by_type.get("expense", {})
    currencies = sorted(set(assets) | set(liabilities) | set(equity) | set(income) | set(expense))
    per_currency = []
    for c in currencies:
        a = assets.get(c, 0)
        li = liabilities.get(c, 0)
        eq = equity.get(c, 0)
        inc = income.get(c, 0)
        exp = expense.get(c, 0)
        # accounting equation with unclosed earnings: assets = liabilities + equity + (income - expense)
        rhs = li + eq + inc - exp
        per_currency.append({"currency": c, "assets_minor": a, "liabilities_minor": li,
                             "equity_minor": eq, "income_minor": inc, "expense_minor": exp,
                             "retained_earnings_minor": inc - exp, "liabilities_plus_equity_minor": rhs,
                             "difference_minor": a - rhs, "balanced": a == rhs})
    return {"generated_at": iso_now(), "currencies": per_currency,
            "balanced": all(c["balanced"] for c in per_currency),
            "basis": "ledger balances only; no fair-value marks or accruals applied"}
