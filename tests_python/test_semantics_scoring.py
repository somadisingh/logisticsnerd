"""Negative controls for the independent end-to-end scorer."""

from datetime import date
from pathlib import Path
import runpy
import unittest


score = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "check-semantics.py"))["score"]


class ScoreTests(unittest.TestCase):
    def accepts(self, case, text):
        reply = dict(status=200, decision="confirmed", checked=True, label="Parcel demo", answer=text)
        return score(case, [reply], date(2026, 12, 19))

    def test_coincidental_values_do_not_excuse_a_dropped_filter_or_wrong_operation(self):
        case = dict(
            turns=["Median freight by customer for shipments over 5 kg last month"],
            group="customer",
            expected={"Orion": 1.57},
        )
        result = (
            "**Median freight by customer**\nOrion · 1.57 BRL\n\nDeliveries · Nov 1, 2026 – Nov 30, 2026"
            " · weight > 5 kg\nSão Paulo time"
        )
        self.assertTrue(self.accepts(case, result))
        for source, replacement in [
            ("Median", "Mean"),
            ("customer", "shipper"),
            ("1.57", "1.72"),
            ("BRL", "USD"),
            ("weight > 5 kg", ""),
            ("weight >", "weight >="),
            ("Nov 1,", "Nov 3,"),
        ]:
            self.assertFalse(self.accepts(case, result.replace(source, replacement)))

    def test_event_and_direction_are_scored(self):
        distinct = dict(
            turns=["Count distinct shippers per customer"],
            expected={"Group": 5},
            group="customer",
            target="shipper",
        )
        text = "**Distinct shippers by customer**\nGroup · 5\n\nDeliveries · São Paulo time"
        self.assertTrue(self.accepts(distinct, text))
        self.assertFalse(
            self.accepts(distinct, text.replace("shippers by customer", "customers by shipper"))
        )
        dispatch = dict(
            turns=["Count parcels dispatched by warehouse"],
            expected={"Group": 5},
            group="warehouse",
            event="sent",
        )
        correct = "**Parcels shipped by warehouse**\nGroup · 5\n\nDispatches · São Paulo time"
        self.assertTrue(self.accepts(dispatch, correct))
        self.assertFalse(self.accepts(dispatch, correct.replace("Dispatches", "Deliveries")))

    def test_reference_rounds_time_with_exact_decimal_ties(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch

        script = Path(__file__).resolve().parents[1] / "scripts" / "parcel-eval-reference.py"
        with patch("sys.argv", [str(script), "2026-12-20"]), redirect_stdout(StringIO()):
            delay = runpy.run_path(str(script))["delay"]
        for seconds, hours in [(18, 0.00), (54, 0.02), (90, 0.02), (126, 0.04)]:
            self.assertEqual(delay([{"late": seconds, "travel": 200000}])[0], hours)
        for late, ratio in [(1, 0.0), (3, 0.00002), (5, 0.00002), (7, 0.00004)]:
            self.assertEqual(delay([{"late": late, "travel": 200000}])[1], ratio)

    def test_scope_units_allow_only_equivalent_precision(self):
        case = dict(turns=["Estimate freight"], expected=17.5, scope=["14 L"])
        text = "Estimated freight to A is BRL 17.50\n\nDeliveries · {}\nSão Paulo time"
        for value in ["14.000 L", "14 L", "14.0 L"]:
            self.assertTrue(self.accepts(case, text.format(value)))
        for value in ["114 L", "14.01 L", "0.14 L", "14 kg"]:
            self.assertFalse(self.accepts(case, text.format(value)))
