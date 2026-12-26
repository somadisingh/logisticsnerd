"""Model-selected operations, exercised with opaque inputs and an explicit authorization context."""

from datetime import date
from unittest import TestCase

from logistics_persistence.parcel_reports import Clarify
from logistics_persistence.semantics.catalog import Access, Condition, Plan
from logistics_persistence.semantics.planner import Selection, offer, resolve

THROUGH = date(2026, 12, 18)
AREA = Access(frozenset(["Depot"]))
NAMES = {"warehouse": ["Depot"], "city": ["Port"]}
BASE = Plan(
    "count",
    date(2026, 12, 1),
    THROUGH,
    (Condition("warehouse", "=", "Depot"), Condition("city", "=", "Port")),
)


def edit(fields, prior=BASE, question="opaque", access=AREA, **values):
    args = dict(
        measure="refine", status="all", calendar="default", rank="none", group_by="none", discard=fields
    )
    args.update(values)
    return resolve(
        offer(question, NAMES, access, THROUGH, prior), Selection(**args), THROUGH, access, prior
    )


class EditTests(TestCase):
    def test_removes_only_requested_user_filters(self):
        changed = edit(["city"])
        self.assertEqual(changed.filters, BASE.filters[:1])
        self.assertEqual(changed.start, BASE.start)
        self.assertEqual(edit(["warehouse"]).filters, BASE.filters[1:])
        self.assertEqual(edit(["city", "warehouse"]).filters, ())
        self.assertEqual(len(BASE.filters), 2)

    def test_removal_and_replacement_in_one_step(self):
        plan = edit(["city"], question="13 days", bindings={"13 days": "lookback"})
        self.assertEqual(plan.start, date(2026, 12, 6))
        self.assertEqual(plan.filters, BASE.filters[:1])
        self.assertEqual(edit(["period"]).start, date(2026, 6, 20))

    def test_rejects_nonexistent_duplicated_and_conflicting_fields(self):
        for fields in [[], ["customer"], ["city", "city"], ["*"], ["rank"], ["group"]]:
            with self.subTest(fields=fields), self.assertRaises(Clarify):
                edit(fields)
        with self.assertRaises(Clarify):
            edit(["city"], question="Port", bindings={"Port": "city"})
        with self.assertRaises(Clarify):
            edit(["city"], question="Port")
        with self.assertRaises(Clarify):
            edit(["city"], measure="count_deliveries")
        with self.assertRaises(Clarify):
            edit(["period"], calendar="last month")

    def test_rechecks_permissions_before_removing_a_filter(self):
        with self.assertRaises(Clarify):
            edit(["warehouse"], access=Access(frozenset(["Other"])))
        with self.assertRaises(Clarify):
            edit(["warehouse"], access=Access(frozenset()))

    def test_preserves_mandatory_inputs_and_ranking_consistency(self):
        flow = Plan("flow", BASE.start, THROUGH, BASE.filters[:1], event="flow")
        with self.assertRaises(Clarify):
            edit(["warehouse"], flow)
        ranked = Plan("count", BASE.start, THROUGH, (), group="shipper", order="desc")
        with self.assertRaises(Clarify):
            edit(["group"], ranked)
        self.assertEqual(edit(["rank"], ranked).group, "shipper")
        self.assertEqual(edit(["rank", "group"], ranked).group, "")

    def test_optional_capabilities_follow_the_same_definition_as_the_compiler(self):
        from logistics_persistence.semantics.edits import removable
        from logistics_persistence.semantics.planner import describe

        for p, expected in [
            (BASE, {"warehouse", "city", "period"}),
            (Plan("flow", BASE.start, THROUGH, BASE.filters[:1], event="flow"), {"period"}),
            (Plan("flow", BASE.start, THROUGH, (), event="flow"), set()),
            (
                Plan("reliability", BASE.start, THROUGH, BASE.filters, seconds=120),
                {"period", "deadline"},
            ),
        ]:
            snapshot = offer("opaque", NAMES, AREA, THROUGH, p)
            self.assertEqual(snapshot.message("opaque", describe(p))["removable"], sorted(expected))
            self.assertEqual(removable(p), expected)
            for field in expected:
                edit([field], p)

    def test_refinements_preserve_the_metric_input_contract(self):
        def roles(p, text):
            spec = offer(text, NAMES, AREA, THROUGH, p)
            branch = next(
                (
                    v["properties"]
                    for v in spec.variants()
                    if "refine" in v["properties"]["measure"]["enum"]
                ),
                None,
            )
            return {} if not branch else branch["bindings"]["properties"]

        for measurement, role in [
            ("1.75 kg", "weight_equal"),
            ("405 g", "weight_equal"),
            ("4.6 l", "volume_equal"),
            ("6250 cm³", "volume_equal"),
        ]:
            pending = Plan("cost", BASE.start, THROUGH, BASE.filters)
            self.assertEqual(roles(pending, measurement)[measurement]["enum"], [role])
            self.assertEqual(len(roles(BASE, measurement)[measurement]["enum"]), 5)
        rate = Plan("reliability", BASE.start, THROUGH, BASE.filters)
        self.assertCountEqual(
            roles(rate, "3 days")["3 days"]["enum"], ["lookback", "transit_less_than", "transit_at_most"]
        )
        flow = Plan("flow", BASE.start, THROUGH, BASE.filters[:1], event="flow")
        self.assertEqual(roles(flow, "6 kg"), {})
        self.assertEqual(roles(flow, "4 days")["4 days"]["enum"], ["lookback"])
        self.assertEqual(roles(flow, "17 hours"), {})
