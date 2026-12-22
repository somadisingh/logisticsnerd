"""A gain elsewhere cannot hide a regression in the paired experiment."""

import json
from pathlib import Path
import runpy
import tempfile
from unittest import TestCase

benchmark = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "scripts/benchmark-parcel-planner.py")
)
case = dict(id="N-test-1", turns=["Count parcels."], expected=10)
correct = dict(
    status=200,
    label="Parcel demo · SQL",
    checked=True,
    ms=30,
    analytics=True,
    answer="**Deliveries**\n10\n\nDeliveries · São Paulo time",
)
proposals = [
    {"measure": "count_deliveries"},
    {"measure": "Count"},
    {"missing": "none", "verdict": "correct"},
]
candidate = dict(correct, prepared=True, decision="model", proposals=proposals)
decline = dict(status=200, checked=False, analytics=False, ms=4, answer="Please clarify.")


class BenchmarkTests(TestCase):
    def compare(self, pairs, *, partial=False):
        cases = []
        lines = []
        for n, (a, b) in enumerate(pairs):
            k = "N-test-" + str(n)
            cases.append(dict(case, id=k))
            for mode, reply in [("model", a), ("evidence", b)]:
                if reply:
                    lines.append(
                        json.dumps(
                            {"id": k, "mode": mode, "pass": 1, "replies": [reply]}, separators=(",", ":")
                        )
                    )
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "test.log"
            log.write_text("\n".join(lines))
            return benchmark["compare"](cases, log, partial)

    def test_improvements_never_cancel_a_lost_answer(self):
        result = self.compare([(correct, decline), (decline, candidate), (decline, candidate)])
        self.assertFalse(result["eligible"])
        self.assertEqual(result["versus"]["model"]["lost"], ["N-test-0"])
        self.assertEqual(result["versus"]["model"]["gained"], ["N-test-1", "N-test-2"])
        self.assertTrue(self.compare([(correct, candidate)])["eligible"])
        self.assertFalse(self.compare([(correct, candidate)], partial=True)["eligible"])
        with self.assertRaises(ValueError):
            self.compare([(correct, candidate), (correct, None)])

    def test_wrong_number_or_missing_review_cannot_pass(self):
        bad = dict(candidate, answer=candidate["answer"].replace("10", "11"))
        self.assertFalse(self.compare([(decline, bad)])["eligible"])
        for change in [
            dict(decision="recovered"),
            dict(decision=None),
            dict(proposals=proposals[:-1]),
            dict(prepared=False),
            dict(analytics=False),
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.compare([(correct, dict(candidate, **change))])

    def test_outage_does_not_count_as_correct_refusal(self):
        outage = dict(decline, answer="The local planner could not verify this request.")
        self.assertEqual(benchmark["classify"](dict(case, expected=None), [outage], [decline]), "error")

    def test_declined_or_wrong_intermediate_turn_breaks_the_trajectory(self):
        question = dict(
            id="U-dialog-1",
            turns=["Count", "keep X", "change X"],
            checks=[dict(expected=10), dict(expected=10), dict(expected=10)],
        )

        def score(middle):
            return benchmark["classify"](question, [correct, middle, correct], [])

        self.assertEqual(score(correct), "passed")
        self.assertEqual(score(decline), "withheld")
        self.assertEqual(score(dict(correct, answer=correct["answer"].replace("10", "9"))), "incorrect")
        with self.assertRaises(ValueError):
            benchmark["classify"](question, [correct, correct], [])
        question["checks"][1] = {"expected": None, "missing": "city"}
        self.assertEqual(score(decline), "clarification quality")
        self.assertEqual(score(dict(decline, answer="Which city?")), "passed")
        self.assertEqual(score(correct), "incorrect")

    def test_evidence_trace_and_revision_budget_are_audited(self):
        for items in [
            [proposals[0], {"measure": "invented"}, proposals[-1]],
            [proposals[0], proposals[-1]],
            [{**proposals[0], "group_by": "city"}, *proposals[1:]],
            [proposals[-1], proposals[-1], *proposals],
            [proposals[0], {"output": "unavailable"}, *proposals[1:]],
        ]:
            with self.subTest(items=items), self.assertRaises(ValueError):
                self.compare([(correct, dict(candidate, proposals=items))])

    def test_one_set_of_historical_scores_cannot_cancel_the_other(self):
        report = benchmark["summarize"](
            [case], {case["id"]: [decline]}, {}, {case["id"]: ["passed", "withheld"]}
        )
        self.assertFalse(report["eligible"])
        self.assertEqual(report["versus"]["historical"]["lost"], [case["id"]])
        self.assertFalse(report["versus"]["model"]["lost"])

    def test_quantitative_case_is_not_counted_as_an_unsupported_request(self):
        c = dict(id="U-refusal-1", turns=["unavailable"], expected=None)
        self.assertEqual(benchmark["classify"](c, [candidate], []), "incorrect")
        self.assertEqual(
            benchmark["classify"](c, [dict(decline, analytics=True)], []), "clarification quality"
        )
        self.assertEqual(benchmark["classify"](c, [decline], []), "passed")

    def test_delta_requires_prior_approval_and_fresh_evidence_for_each_changed_field(self):
        from collections import Counter

        audit = benchmark["audit"]
        proposal = {"measure": "refine", "status": "late"}
        patch = [{"action": "amend"}, proposal, {"status": "Late"}, proposals[-1]]
        tests = dict(case, turns=["Count parcels.", "Late only"])
        audit(tests, [candidate, dict(candidate, proposals=patch)], Counter())
        for prior, change in [
            (decline, patch),
            (candidate, patch[:2] + patch[-1:]),
            (candidate, patch[:2] + [{"status": "absent"}, proposals[-1]]),
            (candidate, patch[1:]),
        ]:
            with self.assertRaises(ValueError):
                audit(tests, [prior, dict(candidate, proposals=change)], Counter())

    def test_independent_inventory_must_be_grounded_and_carried_through(self):
        from collections import Counter

        audit = benchmark["audit"]
        inventory = [
            {"output": "count"},
            {"inspect": "Count"},
            {"coverage": "available", "rank": "none", "status": "all"},
        ]
        audit(case, [dict(candidate, proposals=inventory + proposals)], Counter())
        for change in (
            {"coverage": "missing data"},
            {"status": "on_time"},
            {"rank": "highest"},
            {"4 days": "lookback"},
            {"2 kg": "preserve"},
        ):
            trace = inventory[:2] + [{**inventory[2], **change}] + proposals
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit(case, [dict(candidate, proposals=trace)], Counter())

        for wrong in ({"inspect": "invented"}, {}):
            trace = [inventory[0], wrong, inventory[2], *proposals]
            with self.assertRaises(ValueError):
                audit(case, [dict(candidate, proposals=trace)], Counter())

        turns = dict(case, turns=case["turns"] * 2)
        restart = [{"reference": "standalone"}, *inventory, *proposals]
        audit(turns, [candidate, dict(candidate, proposals=restart)], Counter())
        update = [{"reference": "dependent"}, *inventory[1:], {"measure": "refine"}, proposals[-1]]
        audit(turns, [candidate, dict(candidate, proposals=update)], Counter())
        with self.assertRaises(ValueError):
            audit(turns, [decline, dict(candidate, proposals=update)], Counter())

    def test_wrong_scope_and_irrelevant_help_fail_even_when_the_number_matches(self):
        assess = benchmark["trajectory"]
        expected = dict(checks=[dict(expected=10, scope_parts=0)])
        reply = dict(correct, answer="**Deliveries**\n10\n\nDeliveries · dates\nSão Paulo time")
        self.assertEqual(assess(expected, [reply]), "passed")
        altered = reply["answer"].replace("dates", "dates · late")
        self.assertEqual(assess(expected, [dict(reply, answer=altered)]), "incorrect")
        unsupported = dict(checks=[dict(expected=None, parcel_response=True)])
        self.assertEqual(assess(unsupported, [decline]), "clarification quality")
        self.assertEqual(assess(unsupported, [dict(decline, label="Parcel demo")]), "passed")

    def test_previous_scope_only_survives_a_declined_followup_when_the_token_is_retained(self):
        from collections import Counter

        audit = benchmark["audit"]
        turns = dict(case, turns=case["turns"] * 3)
        retry = dict(decline, retained=True, proposals=[{"reference": "dependent"}])
        accepted = dict(
            candidate,
            proposals=[
                {"reference": "dependent"},
                {"inspect": "Count"},
                {"coverage": "available", "rank": "none", "status": "all"},
                {"measure": "refine"},
                proposals[-1],
            ],
        )
        audit(turns, [candidate, retry, accepted], Counter())
        for invalid in [
            decline,
            dict(retry, checked=True),
            dict(retry, proposals=[{"reference": "standalone"}]),
        ]:
            with self.assertRaises(ValueError):
                audit(turns, [candidate, invalid, accepted], Counter())

    def test_duration_audit_rejects_a_changed_role(self):
        from collections import Counter

        audit = benchmark["audit"]
        turns = dict(case, turns=["Count parcels over the last 5 days."])

        def trace(role):
            return dict(
                candidate,
                proposals=[
                    {"output": "count"},
                    {"inspect": "Count"},
                    {"coverage": "available", "rank": "none", "status": "all"},
                    {"5 days": "lookback"},
                    {"measure": "count_deliveries", "5 days": role},
                    {"measure": "Count", "5 days": "5 days"},
                    proposals[-1],
                ],
            )

        audit(turns, [trace("lookback")], Counter())
        with self.assertRaises(ValueError):
            audit(turns, [trace("transit_at_most")], Counter())
