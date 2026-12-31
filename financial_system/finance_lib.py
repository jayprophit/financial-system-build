"""Pure-stdlib deterministic personal/business finance calculations (WP-CAP-01).

All monetary values are integer *minor units* (pence/cents) and every
calculation uses decimal.Decimal with ROUND_HALF_UP. No binary floating point
is used for authoritative monetary results. These are calculation primitives:
they do not post to the ledger and do not execute payments, trades or credit.

Outputs are clearly labelled simulated/illustrative and carry no guarantee.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

SUPPORTED_CURRENCIES = {
    # code: (minor units per major unit, decimal places)
    "GBP": (100, 2), "USD": (100, 2), "EUR": (100, 2), "CAD": (100, 2),
    "AUD": (100, 2), "NZD": (100, 2), "CHF": (100, 2), "SGD": (100, 2),
    "HKD": (100, 2), "INR": (100, 2), "CNY": (100, 2), "SEK": (100, 2),
    "NOK": (100, 2), "DKK": (100, 2), "PLN": (100, 2), "ZAR": (100, 2),
    "BRL": (100, 2), "MXN": (100, 2), "AED": (100, 2), "SAR": (100, 2),
    "JPY": (1, 0), "KRW": (1, 0), "VND": (1, 0),
    "KWD": (1000, 3), "BHD": (1000, 3), "OMR": (1000, 3),
}

# Versioned, researched *configuration* profiles - NOT tax or legal advice.
# Every profile records its effective date and source status so that
# jurisdiction-specific engines can be versioned rather than hardcoded as
# universal assumptions. Rates here are deliberately conservative placeholders
# for calculation plumbing and must be replaced with authoritative data before
# any real-world use.
JURISDICTIONS = {
    "GB": {"name": "United Kingdom", "currency": "GBP", "tax_label": "VAT",
           "standard_rate_pct": "20", "fiscal_year_start": "04-06",
           "locale": "en-GB", "effective_from": "2026-01-01",
           "source_status": "researched_configuration_not_tax_advice",
           "status": "partial_configuration"},
    "US": {"name": "United States (federal)", "currency": "USD", "tax_label": "Sales tax (state/local)",
           "standard_rate_pct": None, "fiscal_year_start": "01-01",
           "locale": "en-US", "effective_from": "2026-01-01",
           "source_status": "researched_configuration_not_tax_advice",
           "status": "partial_configuration"},
    "DE": {"name": "Germany", "currency": "EUR", "tax_label": "USt",
           "standard_rate_pct": "19", "fiscal_year_start": "01-01",
           "locale": "de-DE", "effective_from": "2026-01-01",
           "source_status": "researched_configuration_not_tax_advice",
           "status": "partial_configuration"},
    "FR": {"name": "France", "currency": "EUR", "tax_label": "TVA",
           "standard_rate_pct": "20", "fiscal_year_start": "01-01",
           "locale": "fr-FR", "effective_from": "2026-01-01",
           "source_status": "researched_configuration_not_tax_advice",
           "status": "partial_configuration"},
    "IE": {"name": "Ireland", "currency": "EUR", "tax_label": "VAT",
           "standard_rate_pct": "23", "fiscal_year_start": "01-01",
           "locale": "en-IE", "effective_from": "2026-01-01",
           "source_status": "researched_configuration_not_tax_advice",
           "status": "partial_configuration"},
    "AU": {"name": "Australia", "currency": "AUD", "tax_label": "GST",
           "standard_rate_pct": "10", "fiscal_year_start": "07-01",
           "locale": "en-AU", "effective_from": "2026-01-01",
           "source_status": "researched_configuration_not_tax_advice",
           "status": "partial_configuration"},
    "CA": {"name": "Canada (federal)", "currency": "CAD", "tax_label": "GST/HST",
           "standard_rate_pct": "5", "fiscal_year_start": "01-01",
           "locale": "en-CA", "effective_from": "2026-01-01",
           "source_status": "researched_configuration_not_tax_advice",
           "status": "partial_configuration"},
    "JP": {"name": "Japan", "currency": "JPY", "tax_label": "Consumption tax",
           "standard_rate_pct": "10", "fiscal_year_start": "04-01",
           "locale": "ja-JP", "effective_from": "2026-01-01",
           "source_status": "researched_configuration_not_tax_advice",
           "status": "partial_configuration"},
    "SG": {"name": "Singapore", "currency": "SGD", "tax_label": "GST",
           "standard_rate_pct": "9", "fiscal_year_start": "01-01",
           "locale": "en-SG", "effective_from": "2026-01-01",
           "source_status": "researched_configuration_not_tax_advice",
           "status": "partial_configuration"},
    "IN": {"name": "India", "currency": "INR", "tax_label": "GST",
           "standard_rate_pct": None, "fiscal_year_start": "04-01",
           "locale": "en-IN", "effective_from": "2026-01-01",
           "source_status": "researched_configuration_not_tax_advice",
           "status": "partial_configuration"},
    "AE": {"name": "United Arab Emirates", "currency": "AED", "tax_label": "VAT",
           "standard_rate_pct": "5", "fiscal_year_start": "01-01",
           "locale": "ar-AE", "effective_from": "2026-01-01",
           "source_status": "researched_configuration_not_tax_advice",
           "status": "partial_configuration"},
    "CH": {"name": "Switzerland", "currency": "CHF", "tax_label": "VAT/MWST",
           "standard_rate_pct": "8.1", "fiscal_year_start": "01-01",
           "locale": "de-CH", "effective_from": "2026-01-01",
           "source_status": "researched_configuration_not_tax_advice",
           "status": "partial_configuration"},
}

ENTITY_TYPES = (
    "individual", "sole_trader", "partnership", "limited_company", "llc",
    "holding_company", "organisation", "charity", "trust", "government",
)


def D(value) -> Decimal:
    """Coerce an int/str/Decimal to Decimal; floats are refused (no binary FP)."""
    if isinstance(value, float):
        raise TypeError("floats are not accepted for monetary calculations; use Decimal or int minor units")
    return value if isinstance(value, Decimal) else Decimal(str(value))


def round_minor(value) -> int:
    return int(D(value).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def parse_amount_minor(amount_major, currency: str) -> int:
    """Convert a major-unit string/Decimal to integer minor units for a currency."""
    if currency not in SUPPORTED_CURRENCIES:
        raise ValueError("unsupported currency: %s" % currency)
    factor, places = SUPPORTED_CURRENCIES[currency]
    q = Decimal(1).scaleb(-places)
    d = D(amount_major).quantize(q, rounding=ROUND_HALF_UP)
    return int((d * factor).to_integral_value(rounding=ROUND_HALF_UP))


def format_minor(amount_minor: int, currency: str) -> str:
    if currency not in SUPPORTED_CURRENCIES:
        raise ValueError("unsupported currency: %s" % currency)
    factor, places = SUPPORTED_CURRENCIES[currency]
    value = (Decimal(int(amount_minor)) / Decimal(factor)).quantize(Decimal(1).scaleb(-places))
    return "%s %.2f" % (currency, value) if places == 2 else "%s %s" % (currency, value)


def _monthly_rate(annual_rate_pct) -> Decimal:
    r = D(annual_rate_pct) / Decimal(100) / Decimal(12)
    if r < 0:
        raise ValueError("annual rate cannot be negative")
    return r


def loan_payment_minor(principal_minor: int, annual_rate_pct, months: int) -> int:
    """Level monthly payment (annuity) rounded half-up to minor units."""
    if principal_minor <= 0 or months <= 0:
        raise ValueError("principal and months must be positive")
    r = _monthly_rate(annual_rate_pct)
    p = Decimal(int(principal_minor))
    if r == 0:
        return round_minor(p / Decimal(months))
    factor = (Decimal(1) + r) ** months
    return round_minor(p * r * factor / (factor - Decimal(1)))


def amortisation_schedule(principal_minor: int, annual_rate_pct, months: int) -> dict:
    """Deterministic amortisation schedule; final payment clears the balance exactly."""
    payment = loan_payment_minor(principal_minor, annual_rate_pct, months)
    r = _monthly_rate(annual_rate_pct)
    balance = Decimal(int(principal_minor))
    rows = []
    total_interest = 0
    for m in range(1, months + 1):
        interest = round_minor(balance * r)
        if m == months:
            principal_part = int(balance)
            pay = principal_part + interest
        else:
            pay = payment
            principal_part = pay - interest
            if principal_part <= 0:
                raise ValueError("payment does not cover interest; term too long or rate too high")
            if principal_part > int(balance):
                principal_part = int(balance)
                pay = principal_part + interest
        balance = balance - principal_part
        total_interest += interest
        rows.append({"month": m, "payment_minor": pay, "interest_minor": interest,
                     "principal_minor": principal_part, "balance_minor": int(balance)})
    return {"payment_minor": payment, "months": months, "rows": rows,
            "total_principal_minor": int(principal_minor),
            "total_interest_minor": total_interest,
            "total_paid_minor": int(principal_minor) + total_interest,
            "simulated": True}


def credit_card_payoff_minor(balance_minor: int, annual_rate_pct, monthly_payment_minor: int,
                             max_months: int = 600) -> dict:
    """Payoff time/interest for a revolving balance; returns months or None if never repaid."""
    if balance_minor < 0 or monthly_payment_minor <= 0 or max_months <= 0:
        raise ValueError("invalid parameters")
    r = _monthly_rate(annual_rate_pct)
    bal = Decimal(int(balance_minor))
    total_interest = 0
    for m in range(1, max_months + 1):
        interest = round_minor(bal * r)
        bal = bal + interest - monthly_payment_minor
        total_interest += interest
        if bal <= 0:
            return {"months": m, "total_interest_minor": total_interest,
                    "total_paid_minor": int(balance_minor) + total_interest,
                    "cleared": True, "simulated": True}
        if bal > Decimal(int(balance_minor)) * 100 and m > 12:
            break
    return {"months": None, "total_interest_minor": total_interest, "cleared": False,
            "simulated": True}


def savings_projection_minor(initial_minor: int, monthly_contribution_minor: int,
                             annual_return_pct, years: int, annual_inflation_pct="0") -> dict:
    """Monthly-compounded savings projection with optional inflation-adjusted value."""
    if years < 0 or initial_minor < 0 or monthly_contribution_minor < 0:
        raise ValueError("invalid parameters")
    i = D(annual_return_pct) / Decimal(100) / Decimal(12)
    bal = Decimal(int(initial_minor))
    months = int(years) * 12
    for _ in range(months):
        bal = bal * (Decimal(1) + i) + Decimal(int(monthly_contribution_minor))
    nominal = round_minor(bal)
    infl = D(annual_inflation_pct) / Decimal(100)
    real = round_minor(bal / ((Decimal(1) + infl) ** int(years))) if infl > 0 else nominal
    return {"nominal_minor": nominal, "real_minor": real, "months": months,
            "contributions_minor": int(initial_minor) + int(monthly_contribution_minor) * months,
            "growth_minor": nominal - int(initial_minor) - int(monthly_contribution_minor) * months,
            "simulated": True, "guaranteed": False}


def pension_projection_minor(annual_salary_minor: int, employee_pct, employer_pct,
                             annual_growth_pct, years: int, existing_pot_minor: int = 0) -> dict:
    """Annual-step illustrative pension pot projection (no tax relief modelling)."""
    if years < 0 or annual_salary_minor < 0 or existing_pot_minor < 0:
        raise ValueError("invalid parameters")
    contribution = round_minor(Decimal(int(annual_salary_minor)) * (D(employee_pct) + D(employer_pct)) / Decimal(100))
    g = D(annual_growth_pct) / Decimal(100)
    pot = Decimal(int(existing_pot_minor))
    total_contrib = 0
    for _ in range(int(years)):
        pot = pot * (Decimal(1) + g) + Decimal(contribution)
        total_contrib += contribution
    return {"projected_pot_minor": round_minor(pot), "annual_contribution_minor": contribution,
            "total_contributions_minor": total_contrib, "years": int(years),
            "simulated": True, "guaranteed": False}


def invoice_totals_minor(lines: list, tax_rate_pct="0", discount_pct="0") -> dict:
    """Invoice totals with line discounts and one tax rate, rounded half-up on tax."""
    if not isinstance(lines, list) or not lines:
        raise ValueError("lines required")
    subtotal = 0
    for line in lines:
        qty = D(line.get("quantity", 1))
        unit = int(line["unit_price_minor"])
        if qty <= 0 or unit < 0:
            raise ValueError("invalid line")
        subtotal += round_minor(qty * unit)
    disc = round_minor(Decimal(subtotal) * D(discount_pct) / Decimal(100))
    net = subtotal - disc
    tax = round_minor(Decimal(net) * D(tax_rate_pct) / Decimal(100))
    return {"subtotal_minor": subtotal, "discount_minor": disc, "net_minor": net,
            "tax_minor": tax, "total_minor": net + tax}


def payroll_breakdown_minor(gross_minor: int, brackets: list, social_rate_pct="0",
                            social_cap_minor: int = 0, pension_rate_pct="0") -> dict:
    """Generic jurisdiction-configurable payroll deduction calculator.

    brackets: [{"up_to_minor": int|None, "rate_pct": "20"}, ...] applied to
    gross progressively. All arithmetic is integer/Decimal half-up. This is a
    calculation engine driven by configuration, not a tax authority.
    """
    if gross_minor < 0:
        raise ValueError("gross cannot be negative")
    remaining = int(gross_minor)
    lower = 0
    tax = 0
    for b in brackets:
        up = b.get("up_to_minor")
        if up is None:
            slice_amt = remaining
        else:
            slice_amt = max(0, min(remaining, int(up) - lower))
        if slice_amt > 0:
            tax += round_minor(Decimal(slice_amt) * D(b["rate_pct"]) / Decimal(100))
            remaining -= slice_amt
        if up is None or remaining <= 0:
            break
        lower = int(up)
    social_base = min(int(gross_minor), int(social_cap_minor)) if social_cap_minor else int(gross_minor)
    social = round_minor(Decimal(social_base) * D(social_rate_pct) / Decimal(100))
    pension = round_minor(Decimal(int(gross_minor)) * D(pension_rate_pct) / Decimal(100))
    net = int(gross_minor) - tax - social - pension
    return {"gross_minor": int(gross_minor), "income_tax_minor": tax, "social_minor": social,
            "pension_minor": pension, "net_minor": net}


def dcf_value_minor(fcf_by_year_minor: list, discount_rate_pct, terminal_growth_pct="0",
                    net_debt_minor: int = 0) -> dict:
    """Simple DCF (illustrative): PV of explicit FCF years + Gordon terminal value, less net debt."""
    r = D(discount_rate_pct) / Decimal(100)
    g = D(terminal_growth_pct) / Decimal(100)
    if r <= g:
        raise ValueError("discount rate must exceed terminal growth")
    pv = Decimal(0)
    for idx, fcf in enumerate(fcf_by_year_minor, start=1):
        pv += Decimal(int(fcf)) / ((Decimal(1) + r) ** idx)
    last = Decimal(int(fcf_by_year_minor[-1]))
    tv = last * (Decimal(1) + g) / (r - g)
    tv_pv = tv / ((Decimal(1) + r) ** len(fcf_by_year_minor))
    enterprise = round_minor(pv + tv_pv)
    equity = enterprise - int(net_debt_minor)
    return {"pv_explicit_minor": round_minor(pv), "pv_terminal_minor": round_minor(tv_pv),
            "enterprise_value_minor": enterprise, "equity_value_minor": equity,
            "simulated": True, "guaranteed": False}


def ev_ebitda_multiple_minor(ebitda_minor: int, multiple) -> int:
    if ebitda_minor < 0 or D(multiple) < 0:
        raise ValueError("invalid inputs")
    return round_minor(Decimal(int(ebitda_minor)) * D(multiple))


def premium_pro_rata_refund_minor(annual_premium_minor: int, days_elapsed: int, days_in_year: int = 365) -> int:
    """Pro-rata insurance premium refund using a 365-day year (or supplied basis)."""
    if annual_premium_minor < 0 or days_elapsed < 0 or days_in_year <= 0 or days_elapsed > days_in_year:
        raise ValueError("invalid parameters")
    return round_minor(Decimal(int(annual_premium_minor)) * Decimal(days_in_year - days_elapsed) / Decimal(days_in_year))


def insurance_claim_payout_minor(claimed_minor: int, excess_minor: int, cover_limit_minor: int) -> int:
    if claimed_minor < 0 or excess_minor < 0 or cover_limit_minor < 0:
        raise ValueError("invalid parameters")
    return max(0, min(int(claimed_minor) - int(excess_minor), int(cover_limit_minor)))


def jurisdiction_profile(code: str, as_of: str | None = None) -> dict:
    """Return a versioned jurisdiction profile (researched configuration, not advice)."""
    if code not in JURISDICTIONS:
        raise KeyError("unsupported jurisdiction: %s" % code)
    prof = dict(JURISDICTIONS[code])
    prof["code"] = code
    prof["disclaimer"] = "researched configuration only; not tax, legal or investment advice"
    return prof


def supported_jurisdictions() -> list:
    return sorted(JURISDICTIONS)


def supported_entity_types() -> list:
    return list(ENTITY_TYPES)
