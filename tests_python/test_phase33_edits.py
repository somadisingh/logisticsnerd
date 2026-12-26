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
