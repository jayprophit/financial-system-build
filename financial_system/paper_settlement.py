"""Deterministic accounting terms for synthetic PAPER orders only.

The same terms are computed before the risk decision and reused for immediate
paper fills. Resting limits are not an execution engine or a cash reservation.
"""

from __future__ import annotations

from dataclasses import dataclass

FEE_BPS = 10
SLIPPAGE_BPS = 3
MAX_SQLITE_INTEGER = 2**63 - 1


@dataclass(frozen=True)
class PaperSettlement:
    price_minor: int
    notional_minor: int
    fee_minor: int
    immediate_fill: bool


def calculate_paper_settlement(side: str, qty: float, price_minor: int,
                               order_type: str, limit_price_minor: int | None) -> PaperSettlement:
    if order_type == "market":
        delta = int(round(price_minor * SLIPPAGE_BPS / 10000))
        fill_price = price_minor + delta if side == "buy" else price_minor - delta
        immediate = True
    else:
        if limit_price_minor is None:
            raise ValueError("paper limit order requires a price")
        fill_price = limit_price_minor
        immediate = ((side == "buy" and fill_price >= price_minor)
                     or (side == "sell" and fill_price <= price_minor))
    notional = int(round(qty * fill_price))
    fee = max(1, int(round(notional * FEE_BPS / 10000)))
    return PaperSettlement(fill_price, notional, fee, immediate)
