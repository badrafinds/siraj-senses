import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from siraj_senses import reconcile_invoice, to_cents, dispatch, tool_schemas

GOOD = dict(lines=[{"quantity": 2, "unit_price": "10.00", "amount": "20.00"},
                   {"quantity": 1, "unit_price": "5.50", "amount": "5.50"}],
            subtotal="25.50", tax="2.55", tax_rate_percent=10,
            total="28.05")


class Reconcile(unittest.TestCase):
    def test_clean_invoice_reconciles(self):
        out = reconcile_invoice(**GOOD)
        assert out["verdict"] == "reconciled" and out["checks_failed"] == 0
        assert out["checks_run"] == 5  # 2 lines + sum + totals + tax rate
        assert out["action"] == "arithmetic_consistent_only"
        assert "not independent" in out["evidence"]


    def test_misread_digit_caught_and_fields_penalised(self):
        bad = dict(GOOD, total="28.50")  # transposed, fluent, plausible
        out = reconcile_invoice(**bad)
        assert out["verdict"] == "failed"
        assert out["action"] == "verify_before_acting"
        assert "total" in out["fields_to_verify"]
        assert "subtotal" in out["fields_to_verify"]  # wrong field unknown


    def test_missing_line_diagnosed_from_residual(self):
        out = reconcile_invoice(
            lines=[{"amount": "20.00"}], subtotal="25.50")
        check = out["checks"][0]
        assert not check["ok"]  # residual 5.50, no line matches it
        out = reconcile_invoice(
            lines=[{"amount": "20.00"}, {"amount": "5.50"}],
            subtotal="31.00")  # residual == a line amount
        assert out["checks"][0]["likely_cause"] == "possible_missing_line"


    def test_duplicated_line_diagnosed(self):
        out = reconcile_invoice(
            lines=[{"amount": "20.00"}, {"amount": "5.50"},
                   {"amount": "5.50"}], subtotal="25.50")
        assert out["checks"][0]["likely_cause"] == "possible_duplicated_line"


    def test_subtotal_taken_as_total_diagnosed(self):
        out = reconcile_invoice(subtotal="25.50", tax="2.55", total="25.50")
        assert out["checks"][0]["likely_cause"] == \
            "subtotal_taken_as_total_suspect"


    def test_discount_not_applied_diagnosed(self):
        out = reconcile_invoice(subtotal="100.00", discount="10.00",
                                tax="9.00", total="109.00")
        assert out["checks"][0]["likely_cause"] == \
            "discount_not_applied_suspect"


    def test_tax_on_prediscount_base_diagnosed(self):
        out = reconcile_invoice(subtotal="100.00", discount="10.00",
                                tax="10.00", tax_rate_percent=10,
                                total="100.00")
        tax_check = [c for c in out["checks"] if c["check"] == "tax_rate"][0]
        assert tax_check["likely_cause"] == "tax_on_prediscount_base_suspect"


    def test_tax_inclusive_lines_diagnosed(self):
        # Lines carry 10% tax inside; subtotal is tax-exclusive.
        out = reconcile_invoice(lines=[{"amount": "110.00"}],
                                subtotal="100.00", tax_rate_percent=10)
        assert out["checks"][0]["likely_cause"] == \
            "tax_inclusive_lines_suspect"


    def test_line_qty_x_price_and_rounding_tolerance(self):
        out = reconcile_invoice(lines=[
            {"quantity": "3.25", "unit_price": "10.00", "amount": "32.50"},
            {"quantity": 3, "unit_price": "3.33", "amount": "10.00"}])
        assert out["verdict"] == "reconciled"  # 999 vs 1000 within 1 cent
        out = reconcile_invoice(lines=[
            {"quantity": 3, "unit_price": "3.33", "amount": "9.00"}])
        assert out["verdict"] == "failed"


    def test_amount_due_equation(self):
        out = reconcile_invoice(total="28.05", payments="10.00",
                                amount_due="18.05")
        assert out["verdict"] == "reconciled"
        out = reconcile_invoice(total="28.05", payments="10.00",
                                amount_due="28.05")
        assert out["verdict"] == "failed"


    def test_missing_fields_skip_never_fill(self):
        out = reconcile_invoice(subtotal="25.50")
        assert out["verdict"] == "incomplete" and out["checks_run"] == 0
        assert "total" in out["missing_fields"]


    def test_money_parsing_locales_and_credit_notes(self):
        assert to_cents("1,234.56") == 123456
        assert to_cents("1.234,56") == 123456
        assert to_cents("(12.30)") == -1230
        assert to_cents("12,30") == 1230
        assert to_cents(7) == 700


    def test_ambiguity_and_precision_refused(self):
        for bad in ("1,234", "1.234", "abc", "", True, None):
            try:
                to_cents(bad)
                raise AssertionError(bad)
            except ValueError:
                pass


    def test_unknown_field_and_bad_rate_refused(self):
        for kwargs in ({"subtotl": "1.00"},
                       {"subtotal": "1.00", "tax": "2.00",
                        "tax_rate_percent": 150}):
            try:
                reconcile_invoice(**kwargs)
                raise AssertionError(kwargs)
            except ValueError:
                pass


    def test_tool_dispatch_and_schema(self):
        names = [t["name"] for t in tool_schemas()]
        assert "senses_reconcile" in names and len(names) == 24
        out = dispatch("senses_reconcile", GOOD)
        assert out["verdict"] == "reconciled"
        out = dispatch("senses_reconcile", {"total": "1,234"})
        assert out["error"] == "bad_invoice"  # error is data, not a guess


if __name__ == '__main__':
    unittest.main()
