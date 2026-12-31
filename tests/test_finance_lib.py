"""Tests for WP-CAP-01 finance_lib deterministic calculation primitives."""
import os
import sys
import unittest
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from financial_system import finance_lib as fl  # noqa: E402


class CurrencyTests(unittest.TestCase):
    def test_minor_unit_roundtrip_for_two_three_and_zero_decimal_currencies(self):
        self.assertEqual(fl.parse_amount_minor("123.45", "GBP"), 12345)
        self.assertEqual(fl.parse_amount_minor("1.234", "KWD"), 1234)
        self.assertEqual(fl.parse_amount_minor("1500", "JPY"), 1500)
        self.assertEqual(fl.format_minor(12345, "GBP"), "GBP 123.45")
        self.assertEqual(fl.format_minor(1234, "KWD"), "KWD 1.234")
        self.assertEqual(fl.format_minor(1500, "JPY"), "JPY 1500")

    def test_half_up_rounding_and_float_refusal(self):
        self.assertEqual(fl.round_minor(Decimal("2.5")), 3)
        self.assertEqual(fl.round_minor(Decimal("1.5")), 2)
        with self.assertRaises(TypeError):
            fl.D(1.5)

    def test_unsupported_currency_rejected(self):
        with self.assertRaises(ValueError):
            fl.parse_amount_minor("1.00", "XXX")


class LoanTests(unittest.TestCase):
    def test_zero_rate_loan_splits_evenly(self):
        s = fl.amortisation_schedule(120000, "0", 12)
        self.assertEqual(s["payment_minor"], 10000)
        self.assertEqual(s["total_interest_minor"], 0)
        self.assertEqual(s["rows"][-1]["balance_minor"], 0)
        self.assertEqual(sum(r["principal_minor"] for r in s["rows"]), 120000)

    def test_interest_bearing_loan_conservation(self):
        s = fl.amortisation_schedule(25000000, "5.25", 300)
        self.assertEqual(s["rows"][-1]["balance_minor"], 0)
        self.assertEqual(s["total_paid_minor"], s["total_principal_minor"] + s["total_interest_minor"])
        self.assertEqual(sum(r["payment_minor"] for r in s["rows"]), s["total_paid_minor"])
        self.assertEqual(sum(r["interest_minor"] for r in s["rows"]), s["total_interest_minor"])
        self.assertGreater(s["total_interest_minor"], 0)
        # interest decreases as balance falls
        self.assertGreaterEqual(s["rows"][0]["interest_minor"], s["rows"][-1]["interest_minor"])
        self.assertTrue(s["simulated"])

    def test_invalid_loan_parameters(self):
        with self.assertRaises(ValueError):
            fl.amortisation_schedule(0, "5", 12)
        with self.assertRaises(ValueError):
            fl.amortisation_schedule(1000, "-1", 12)
        with self.assertRaises(ValueError):
            fl.loan_payment_minor(1000, "5", 0)

    def test_credit_card_payoff(self):
        res = fl.credit_card_payoff_minor(500000, "19.9", 20000)
        self.assertTrue(res["cleared"])
        self.assertGreater(res["months"], 0)
        self.assertGreater(res["total_interest_minor"], 0)
        # paying only interest / less than interest never clears
        never = fl.credit_card_payoff_minor(1000000, "24", 1)
        self.assertFalse(never["cleared"])
        self.assertIsNone(never["months"])


class SavingsPensionTests(unittest.TestCase):
    def test_savings_projection_values(self):
        r = fl.savings_projection_minor(1000000, 50000, "5", 10, "2.5")
        self.assertEqual(r["months"], 120)
        self.assertTrue(r["simulated"])
        self.assertFalse(r["guaranteed"])
        self.assertGreater(r["nominal_minor"], 1000000 + 50000 * 120)
        self.assertLess(r["real_minor"], r["nominal_minor"])
        self.assertEqual(r["growth_minor"], r["nominal_minor"] - r["contributions_minor"])

    def test_savings_zero_growth_and_inflation_default(self):
        r = fl.savings_projection_minor(100000, 0, "0", 1)
        self.assertEqual(r["nominal_minor"], 100000)
        self.assertEqual(r["real_minor"], 100000)

    def test_pension_projection(self):
        r = fl.pension_projection_minor(4000000, "5", "3", "4", 20, 1000000)
        self.assertEqual(r["annual_contribution_minor"], 320000)
        self.assertEqual(r["total_contributions_minor"], 320000 * 20)
        self.assertGreater(r["projected_pot_minor"], 1000000 + 320000 * 20)
        self.assertFalse(r["guaranteed"])


class InvoicePayrollTests(unittest.TestCase):
    def test_invoice_totals_half_up_and_discount(self):
        t = fl.invoice_totals_minor([{"quantity": "3", "unit_price_minor": 3333}], tax_rate_pct="20", discount_pct="10")
        self.assertEqual(t["subtotal_minor"], 9999)
        self.assertEqual(t["discount_minor"], 1000)
        self.assertEqual(t["net_minor"], 8999)
        self.assertEqual(t["tax_minor"], 1800)
        self.assertEqual(t["total_minor"], 10799)

    def test_invoice_invalid_lines(self):
        with self.assertRaises(ValueError):
            fl.invoice_totals_minor([])
        with self.assertRaises(ValueError):
            fl.invoice_totals_minor([{"quantity": "0", "unit_price_minor": 100}])

    def test_payroll_progressive_brackets_and_caps(self):
        brackets = [{"up_to_minor": 5000000, "rate_pct": "0"}, {"up_to_minor": None, "rate_pct": "20"}]
        p = fl.payroll_breakdown_minor(8000000, brackets, social_rate_pct="10", social_cap_minor=6000000, pension_rate_pct="5")
        # 30,000 above allowance at 20% = 6,000; social on capped 60,000 = 6,000; pension 4,000
        self.assertEqual(p["income_tax_minor"], 600000)
        self.assertEqual(p["social_minor"], 600000)
        self.assertEqual(p["pension_minor"], 400000)
        self.assertEqual(p["net_minor"], 8000000 - 600000 - 600000 - 400000)
        with self.assertRaises(ValueError):
            fl.payroll_breakdown_minor(-1, brackets)


class ValuationInsuranceJurisdictionTests(unittest.TestCase):
    def test_dcf_monotonic_and_equity_bridge(self):
        base = fl.dcf_value_minor([5000000, 5500000, 6000000], "10", "2", 2000000)
        tight = fl.dcf_value_minor([5000000, 5500000, 6000000], "12", "2", 2000000)
        self.assertLess(tight["enterprise_value_minor"], base["enterprise_value_minor"])
        self.assertEqual(base["equity_value_minor"], base["enterprise_value_minor"] - 2000000)
        self.assertFalse(base["guaranteed"])
        with self.assertRaises(ValueError):
            fl.dcf_value_minor([1000], "3", "3")

    def test_multiples_and_insurance(self):
        self.assertEqual(fl.ev_ebitda_multiple_minor(1234567, "8.5"), fl.round_minor(Decimal(1234567) * Decimal("8.5")))
        self.assertEqual(fl.premium_pro_rata_refund_minor(36500, 100, 365), 26500)
        self.assertEqual(fl.insurance_claim_payout_minor(500000, 100000, 300000), 300000)
        self.assertEqual(fl.insurance_claim_payout_minor(80000, 100000, 300000), 0)
        with self.assertRaises(ValueError):
            fl.premium_pro_rata_refund_minor(1000, 400, 365)

    def test_jurisdiction_profiles_are_versioned_and_disclaimed(self):
        codes = fl.supported_jurisdictions()
        self.assertGreaterEqual(len(codes), 10)
        self.assertIn("GB", codes)
        self.assertIn("JP", codes)
        for code in codes:
            p = fl.jurisdiction_profile(code)
            self.assertEqual(p["code"], code)
            self.assertIn(p["currency"], fl.SUPPORTED_CURRENCIES)
            self.assertTrue(p["effective_from"])
            self.assertEqual(p["source_status"], "researched_configuration_not_tax_advice")
            self.assertIn("not tax", p["disclaimer"])
        self.assertEqual(len(set(fl.supported_entity_types())), len(fl.ENTITY_TYPES))
        self.assertIn("limited_company", fl.ENTITY_TYPES)
        self.assertIn("government", fl.ENTITY_TYPES)
        with self.assertRaises(KeyError):
            fl.jurisdiction_profile("ZZ")


if __name__ == "__main__":
    unittest.main()
