"""API integration tests for the finance calculation endpoints (FIN-B005)."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (ROOT, os.path.join(ROOT, "tests_app")):
    if p not in sys.path:
        sys.path.insert(0, p)

from test_financial_system import ApiTestCase  # noqa: E402


class FinanceApiTests(ApiTestCase):
    def fp(self, op, body, tok=None):
        return self.call("POST", "/api/v1/finance/" + op, body, tok=tok or self.viewer)

    def test_loan_endpoints(self):
        st, r = self.fp("loans/payment", {"principal_minor": 120000, "annual_rate_pct": "0", "months": 12})
        self.assertEqual(st, 200)
        self.assertEqual(r["payment_minor"], 10000)
        self.assertTrue(r["simulated"])
        self.assertEqual(r["execution"], "calculation_only_no_financial_execution")
        st, s = self.fp("loans/amortisation", {"principal_minor": 2500000, "annual_rate_pct": "5.25", "months": 60})
        self.assertEqual(st, 200)
        self.assertEqual(s["rows"][-1]["balance_minor"], 0)

    def test_currency_invoice_savings_and_jurisdiction(self):
        st, r = self.fp("currency/parse", {"amount": "123.45", "currency": "GBP"})
        self.assertEqual((st, r["amount_minor"]), (200, 12345))
        st, r = self.fp("invoices/totals", {"lines": [{"quantity": "2", "unit_price_minor": 5000}], "tax_rate_pct": "20"})
        self.assertEqual((st, r["total_minor"]), (200, 12000))
        st, r = self.fp("savings/projection", {"initial_minor": 100000, "monthly_contribution_minor": 0, "annual_return_pct": "0", "years": 1})
        self.assertEqual(r["nominal_minor"], 100000)
        st, r = self.fp("jurisdictions/profile", {"code": "GB"})
        self.assertEqual(st, 200)
        self.assertIn("not tax", r["disclaimer"])
        st, r = self.fp("jurisdictions/list", {})
        self.assertIn("GB", r["jurisdictions"])

    def test_payroll_valuation_and_insurance(self):
        brackets = [{"up_to_minor": 5000000, "rate_pct": "0"}, {"up_to_minor": None, "rate_pct": "20"}]
        st, r = self.fp("payroll/breakdown", {"gross_minor": 8000000, "brackets": brackets})
        self.assertEqual((st, r["income_tax_minor"]), (200, 600000))
        st, r = self.fp("valuation/dcf", {"fcf_by_year_minor": [100000], "discount_rate_pct": "10", "terminal_growth_pct": "2"})
        self.assertEqual(st, 200)
        self.assertFalse(r["guaranteed"])
        st, r = self.fp("insurance/claim-payout", {"claimed_minor": 500000, "excess_minor": 100000, "cover_limit_minor": 300000})
        self.assertEqual(r["payout_minor"], 300000)

    def test_invalid_inputs_and_auth(self):
        st, r = self.fp("loans/payment", {"principal_minor": 1000, "annual_rate_pct": "5", "months": 0})
        self.assertEqual(st, 422)
        st, r = self.fp("currency/parse", {"amount": "1.00", "currency": "XXX"})
        self.assertEqual(st, 422)
        st, r = self.fp("unknown/op", {})
        self.assertEqual(st, 404)
        st, r = self.fp("loans/payment", {"principal_minor": 1000, "annual_rate_pct": "5", "months": 12}, tok="bad")
        self.assertEqual(st, 401)


if __name__ == "__main__":
    unittest.main()
