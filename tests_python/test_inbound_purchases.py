"""Inbound purchases report: pure classification, no database needed."""
import importlib.util
from datetime import date
from pathlib import Path
import unittest

_PATH = Path(__file__).resolve().parents[1] / "logistics_persistence" / "inbound.py"
_SPEC = importlib.util.spec_from_file_location("inbound", _PATH)
inbound = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(inbound)

AS_OF = date(2026, 12, 30)


def row(line, expected, ordered=10, received=0, supplier=1, currency="USD"):
    return {"purchase_order_id": 100 + line, "po_line_id": line, "supplier_id": supplier,
            "item_id": 7, "currency": currency, "expected_date": expected,
            "ordered_quantity": ordered, "received_quantity": received}


class InboundPurchasesTest(unittest.TestCase):
    def test_classifies_overdue_due_soon_scheduled_and_complete(self):
        report = inbound.build_inbound_report([
            row(1, "2026-12-20", received=4),          # overdue, 6 outstanding
            row(2, "2027-01-05"),                       # due within 14 days
            row(3, "2027-03-01"),                       # scheduled
            row(4, "2026-12-01", received=10),          # complete
        ], as_of=AS_OF, due_within_days=14)
        self.assertEqual([line["po_line_id"] for line in report["lines"]], [1, 2, 3])
        self.assertEqual([line["status"] for line in report["lines"]],
                         ["overdue", "due_soon", "scheduled"])
        self.assertEqual(report["lines"][0]["outstanding_quantity"], 6)
        self.assertEqual(report["lines"][0]["days_overdue"], 10)
        self.assertEqual(report["lines"][1]["days_until_due"], 6)
        self.assertEqual(report["summary"], {
            "as_of": "2026-12-30", "due_within_days": 14, "outstanding_lines": 3,
            "overdue_lines": 1, "due_soon_lines": 1, "scheduled_lines": 1,
            "complete_lines": 1, "outstanding_quantity": 26,
            "overdue_quantity": 6})

    def test_expected_today_is_due_soon_not_overdue(self):
        report = inbound.build_inbound_report([row(1, AS_OF)], as_of=AS_OF)
        self.assertEqual(report["lines"][0]["status"], "due_soon")
        self.assertEqual(report["lines"][0]["days_overdue"], 0)

    def test_summarises_by_supplier_and_currency_without_mixing(self):
        report = inbound.build_inbound_report([
            row(1, "2026-12-20", supplier=1, currency="USD"),
            row(2, "2027-02-01", supplier=1, currency="EUR", ordered=3),
            row(3, "2026-12-25", supplier=2, currency="USD", ordered=5, received=5),
        ], as_of=AS_OF)
        self.assertEqual(report["by_supplier"], [
            {"supplier_id": 1, "currency": "EUR", "outstanding_lines": 1,
             "overdue_lines": 0, "outstanding_quantity": 3},
            {"supplier_id": 1, "currency": "USD", "outstanding_lines": 1,
             "overdue_lines": 1, "outstanding_quantity": 10}])
        self.assertEqual(report["by_currency"], [
            {"currency": "EUR", "outstanding_lines": 1, "outstanding_quantity": 3},
            {"currency": "USD", "outstanding_lines": 1, "outstanding_quantity": 10}])

    def test_overdue_lines_sort_before_later_expected_dates(self):
        report = inbound.build_inbound_report([
            row(9, "2027-01-02"), row(8, "2026-12-29"), row(7, "2026-12-01"),
        ], as_of=AS_OF)
        self.assertEqual([line["po_line_id"] for line in report["lines"]], [7, 8, 9])

    def test_rejects_bad_quantities_dates_and_window(self):
        for bad in ([row(1, "2027-01-01", received=11)],
                    [row(1, "2027-01-01", ordered=0)],
                    [row(1, "not-a-date")],
                    [row(1, "2027-01-01", ordered=True)]):
            with self.assertRaises(ValueError):
                inbound.build_inbound_report(bad, as_of=AS_OF)
        with self.assertRaises(ValueError):
            inbound.build_inbound_report([], as_of=AS_OF, due_within_days=366)

    def test_empty_report_is_zeroed(self):
        report = inbound.build_inbound_report([], as_of=AS_OF)
        self.assertEqual(report["lines"], [])
        self.assertEqual(report["summary"]["outstanding_quantity"], 0)
        self.assertEqual(report["by_supplier"], [])


if __name__ == "__main__":
    unittest.main()
