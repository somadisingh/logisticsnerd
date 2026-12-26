from datetime import date
from unittest import TestCase

from pydantic import ValidationError

from logistics_persistence.parcel_reports import Clarify
from logistics_persistence.semantics.catalog import Access
from logistics_persistence.semantics.planner import (
    PlanningRequest,
    Selection,
    offer,
    resolve,
    describe,
)

NAMES = {
    "customer": ["Orchid Parts"],
    "shipper": ["Kimura"],
    "city": ["Málaga"],
    "warehouse": ["WH77"],
    "carrier": ["Wind Post"],
}
THROUGH = date(2026, 12, 18)


def request(text, selection, prior=None, access=Access()):
    spec = offer(text, NAMES, access, THROUGH, prior)
    return resolve(spec, Selection(**selection), THROUGH, access, prior)


def aggregate(measure, **fields):
    return dict(
        dict(measure=measure, calendar="default", group_by="none", status="all", rank="none"), **fields
    )


class ModelPlannerTests(TestCase):
    def test_no_language_parser_or_default_intent(self):
        # Same opaque string, two authorized model choices. The application
        # cannot decide what operation, ranking, date or groups to use.
        text = "a future user's vocabulary"
        first = request(text, aggregate("median_freight", group_by="customer", calendar="last month"))
        second = request(
            text,
            aggregate("count_dispatches", group_by="warehouse", rank="highest", calendar="yesterday"),
        )
        self.assertEqual(
            (first.metric, first.target, first.group, first.start),
            ("median", "freight", "customer", date(2026, 11, 1)),
        )
        self.assertEqual(
            (second.metric, second.event, second.order, second.start),
            ("count", "shipment", "desc", THROUGH),
        )
        for measure in ["unsupported", "guide", "SELECT 1", "refine"]:
            with self.assertRaises(Clarify):
                request(text, dict(measure=measure))

    def test_same_duration_can_be_a_lookback_or_target_but_never_both(self):
        question = "Málaga WH77 14 days 50 days"

        def carrier(a, b):
            return dict(
                measure="carrier_reliability",
                calendar="default",
                bindings={"14 days": a, "50 days": b, "WH77": "warehouse", "Málaga": "city"},
            )

        a = request(question, carrier("lookback", "transit_at_most"))
        b = request(question, carrier("transit_less_than", "lookback"))
        self.assertEqual((a.seconds, a.deadline_op, a.start), (50 * 86400, "<=", date(2026, 12, 5)))
        self.assertEqual((b.seconds, b.deadline_op, b.start), (14 * 86400, "<", date(2026, 10, 30)))
        for change in [
            carrier("lookback", "lookback"),
            carrier("transit_equal", "lookback"),
            carrier("transit_at_most", "transit_at_most"),
        ]:
            with self.assertRaises(Clarify):
                request(question, change)

    def test_literals_and_operators_are_grounded_for_any_wording(self):
        for quantity in (1, 7, 200, 555, 2011):
            question = f"WH77 {quantity} g"
            for role, op, inverse in [
                ("greater_than", ">", "<="),
                ("less_than", "<", ">="),
                ("at_least", ">=", "<"),
                ("at_most", "<=", ">"),
            ]:
                for matching, expected in [("include", op), ("exclude", inverse)]:
                    s = aggregate(
                        "count_deliveries",
                        matching=matching,
                        bindings={"WH77": "warehouse", f"{quantity} g": "weight_" + role},
                    )
                    p = request(question, s)
                    self.assertEqual(p.value("weight"), quantity)
                    self.assertEqual(next(f.operator for f in p.filters if f.field == "weight"), expected)
                    self.assertEqual(p.value("warehouse"), "WH77")

    def test_no_invented_dropped_or_retyped_names_or_quantities(self):
        text = "Orchid Parts 2.4 kg"
        for bindings in [
            {"Orchid Parts": "customer"},
            {"2.4 kg": "weight_at_most"},
            {"Orchid Parts": "shipper", "2.4 kg": "weight_at_most"},
            {"Orchid Parts": "customer", "2.4 kg": "volume_greater_than"},
            {"Orchid Parts": "customer", "5 kg": "weight_greater_than"},
            {"Orchid Parts": "customer", "2.4 kg": "weight_at_most", "WH77": "warehouse"},
        ]:
            with self.subTest(bindings=bindings), self.assertRaises(Clarify):
                request(text, aggregate("count_deliveries", matching="include", bindings=bindings))
        with self.assertRaises(ValidationError):
            PlanningRequest(question=text, selection=dict(measure="sum_freight", sql="SELECT 1"))
        for q in ["1.4 stones", "-2 kg", "190 dollars", "WQ44", "5 kg and 5 kg", "2026-02-30"]:
            with self.subTest(q=q), self.assertRaises(Clarify):
                request(q, aggregate("count_deliveries"))

    def test_catalog_and_event_permissions_are_independent_of_model(self):
        for choice in [
            aggregate("count_dispatches", group_by="customer"),
            aggregate("distinct_customer", group_by="customer"),
            aggregate("count_receipts", status="late"),
            aggregate("sum_transit", rank="highest"),
            aggregate("avg_freight", group_by="cash"),
            dict(measure="warehouse_flow", calendar="default", rank="none"),
        ]:
            with self.subTest(choice=choice), self.assertRaises(Clarify):
                request("any words", choice)
        for access in [
            Access(frozenset({"WH90"})),
            Access(frozenset()),
            Access(measures=frozenset({"flow"})),
        ]:
            with self.assertRaises(Clarify):
                request(
                    "WH77", aggregate("count_deliveries", bindings={"WH77": "warehouse"}), access=access
                )

    def test_refine_is_model_selected_and_only_replaces_changed_fields(self):
        a = request(
            "Malaga WH77 900 g",
            aggregate(
                "count_deliveries",
                calendar="last month",
                matching="include",
                bindings={"Málaga": "city", "WH77": "warehouse", "900 g": "weight_less_than"},
            ),
        )
        b = request(
            "800 g", aggregate("refine", matching="include", bindings={"800 g": "weight_greater_than"}), a
        )
        self.assertEqual(
            (b.value("weight"), b.start, b.value("city"), b.value("warehouse")),
            (800, date(2026, 11, 1), "Málaga", "WH77"),
        )
        c = request(
            "800 g",
            aggregate("count_deliveries", matching="include", bindings={"800 g": "weight_greater_than"}),
            a,
        )
        self.assertIsNone(c.value("warehouse"))
        self.assertIsNone(c.value("city"))
        with self.assertRaises(Clarify):
            request("arbitrary", aggregate("refine", calendar="yesterday"), a, Access(frozenset({"WH11"})))

    def test_quote_requires_exact_units_and_rechecks_during_followup(self):
        partial = request(
            "Malaga 3 kg",
            dict(
                measure="freight_quote",
                matching="include",
                calendar="default",
                bindings={"Málaga": "city", "3 kg": "weight_equal"},
            ),
        )
        self.assertEqual(describe(partial)["missing"], "size")
        complete = request(
            "0.012 m³",
            aggregate("refine", matching="include", bindings={"0.012 m³": "volume_equal"}),
            partial,
        )
        self.assertEqual((complete.mass, complete.size, complete.missing()), (3000, 12000, ""))
        with self.assertRaises(Clarify):
            request(
                "4 L", aggregate("refine", matching="include", bindings={"4 l": "volume_at_least"}), partial
            )

    def test_iso_windows_and_one_sided_bounds(self):
        p = request(
            "2026-11-01 2026-11-30",
            aggregate("count_deliveries", bindings={"2026-11-01 to 2026-11-30": "dates"}),
        )
        self.assertEqual((p.start, p.end), (date(2026, 11, 1), date(2026, 11, 30)))
        for d in ["2026-12-19", "2020-01-02"]:
            with self.assertRaises(Clarify):
                request(d, aggregate("count_deliveries", bindings={d: "since"}))

    def test_catalog_offers_compatible_inputs_and_unambiguous_names(self):
        choices = offer("Kimura 8 kg 5 L", NAMES, Access(), THROUGH)
        measures = {m for v in choices.variants() for m in v["properties"]["measure"]["enum"]}
        self.assertIn("shipper_delay", measures)
        self.assertNotIn("customer_delay", measures)
        self.assertNotIn("freight_quote", measures)
        spec = offer("Malaga 8 kg 5 L", NAMES, Access(), THROUGH)
        quote = next(v for v in spec.variants() if "freight_quote" in v["properties"]["measure"]["enum"])
        slots = quote["properties"]["bindings"]["properties"]
        self.assertEqual(slots["8 kg"]["enum"], ["weight_equal"])
        self.assertEqual(slots["5 l"]["enum"], ["volume_equal"])
        names = dict(NAMES, carrier=["Orchid", "Kimura"])
        self.assertEqual(set(offer("Orchid Parts", names, Access(), THROUGH).bindings), {"Orchid Parts"})
        with self.assertRaises(Clarify):
            offer("Kimura", names, Access(), THROUGH)

    def test_every_authorized_measure_has_one_output_type_and_no_constant_grouping(self):
        from logistics_persistence.semantics.planner import MEASURES

        for access in (
            Access(),
            Access(measures=frozenset({"distinct", "min"})),
            Access(measures=frozenset()),
        ):
            spec = offer("WH77 Málaga", NAMES, access, THROUGH)
            families = spec.outcomes()
            enabled = [key for key, (metric, _, _) in MEASURES.items() if metric in access.measures]
            self.assertCountEqual([key for members in families.values() for key in members], enabled)
            for branch in spec.variants():
                fields = branch["properties"]
                if "group_by" in fields:
                    self.assertNotIn("warehouse", fields["group_by"]["enum"])
                    self.assertNotIn("city", fields["group_by"]["enum"])
                    self.assertIn("customer", fields["group_by"]["enum"])
            self.assertNotIn("continue previous request", families)
        prior = request("WH77", aggregate("count_deliveries", bindings={"WH77": "warehouse"}))
        following = offer("Malaga", NAMES, Access(), THROUGH, prior)
        self.assertEqual(following.outcomes()["continue previous request"], ["refine"])
