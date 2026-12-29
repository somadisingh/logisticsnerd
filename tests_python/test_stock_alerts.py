"""Stock alerts report: expiry, holds, over-reservation, demand shortfall."""
import unittest
from datetime import date

from logistics_persistence.stock_alerts import build_stock_alerts

AS_OF = date(2026, 12, 30)


def lot(**over):
    row = {"lot_id": 1, "item_id": 10, "lot_number": "L1", "expiry_date": None,
           "on_hand": 5, "allocated": 0, "on_hold": False}
    return row | over


def alerts(**over):
    args = {"as_of": AS_OF, "expiry_within_days": 30, "lots": [], "levels": [], "demands": []}
    return build_stock_alerts(**(args | over))


class StockAlertsTests(unittest.TestCase):
    def test_expired_and_expiring_lots_with_stock(self):
        out = alerts(lots=[
            lot(lot_id=1, expiry_date=date(2026, 12, 29)),
            lot(lot_id=2, expiry_date=date(2027, 1, 15)),
            lot(lot_id=3, expiry_date=date(2027, 3, 1)),
            lot(lot_id=4, expiry_date=date(2026, 12, 1), on_hand=0),
            lot(lot_id=5, expiry_date=AS_OF),
        ])
        kinds = [(a["kind"], a["lot_id"]) for a in out["alerts"]]
        self.assertIn(("expired_lot", 1), kinds)
        self.assertIn(("expiring_lot", 2), kinds)
        self.assertIn(("expiring_lot", 5), kinds)  # expiry day itself is not expired
        self.assertNotIn(3, [a["lot_id"] for a in out["alerts"]])
        self.assertNotIn(4, [a["lot_id"] for a in out["alerts"]])
        expired = next(a for a in out["alerts"] if a["kind"] == "expired_lot")
        self.assertEqual((expired["severity"], expired["days_overdue"]), ("critical", 1))

    def test_held_and_allocated_unusable_lots(self):
        out = alerts(lots=[
            lot(lot_id=1, on_hold=True),
            lot(lot_id=2, on_hold=True, allocated=3),
            lot(lot_id=3, expiry_date=date(2026, 12, 1), allocated=2),
        ])
        kinds = [(a["kind"], a["lot_id"]) for a in out["alerts"]]
        self.assertIn(("held_lot", 1), kinds)
        self.assertIn(("allocated_unusable_lot", 2), kinds)
        self.assertIn(("allocated_unusable_lot", 3), kinds)

    def test_over_and_fully_reserved_levels(self):
        out = alerts(levels=[
            {"item_id": 1, "location_id": 1, "on_hand": 5, "reserved": 8},
            {"item_id": 2, "location_id": 1, "on_hand": 5, "reserved": 5},
            {"item_id": 3, "location_id": 1, "on_hand": 5, "reserved": 2},
            {"item_id": 4, "location_id": 1, "on_hand": 0, "reserved": 0},
        ])
        by_item = {a["item_id"]: a for a in out["alerts"]}
        self.assertEqual(by_item[1]["kind"], "over_reserved")
        self.assertEqual(by_item[1]["available"], -3)
        self.assertEqual(by_item[2]["kind"], "fully_reserved")
        self.assertNotIn(3, by_item)
        self.assertNotIn(4, by_item)

    def test_unfulfilled_demand_shortfall(self):
        out = alerts(demands=[
            {"demand_line_id": 1, "order_ref": "o1", "item_id": 1, "quantity": 10,
             "reserved": 4, "shipped": 3, "delivered": 3, "status": "received"},
            {"demand_line_id": 2, "order_ref": "o2", "item_id": 1, "quantity": 10,
             "reserved": 7, "shipped": 3, "delivered": 0, "status": "allocated"},
        ])
        self.assertEqual(len(out["alerts"]), 1)
        self.assertEqual(out["alerts"][0]["shortfall"], 3)
        self.assertEqual(out["alerts"][0]["order_ref"], "o1")

    def test_summary_counts_and_severity_order(self):
        out = alerts(
            lots=[lot(expiry_date=date(2026, 12, 1)), lot(lot_id=2, on_hold=True)],
            levels=[{"item_id": 1, "location_id": 1, "on_hand": 5, "reserved": 5}])
        self.assertEqual([a["severity"] for a in out["alerts"]],
                         ["critical", "warning", "info"])
        self.assertEqual(out["summary"]["total"], 3)
        self.assertEqual(out["summary"]["by_severity"],
                         {"critical": 1, "warning": 1, "info": 1})
        self.assertEqual(out["as_of"], "2026-12-30")

    def test_invalid_inputs_rejected(self):
        with self.assertRaises(ValueError):
            alerts(expiry_within_days=-1)
        with self.assertRaises(ValueError):
            alerts(expiry_within_days=366)
        with self.assertRaises(ValueError):
            build_stock_alerts(as_of="30-12-2026", lots=[], levels=[], demands=[])


if __name__ == "__main__":
    unittest.main()
