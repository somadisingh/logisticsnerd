"""A gain elsewhere cannot hide a regression in the paired experiment."""

from collections import Counter
from pathlib import Path
import runpy
from unittest import TestCase

benchmark = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "scripts/benchmark-parcel-phase33.py")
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
inventory = [
    {"action": "report"},
    {"output": "count"},
    {"inspect": "Count"},
    {"coverage": "available", "rank": "none", "status": "all"},
]
approved = {"missing": "none", "verdict": "correct"}
measure = {"measure": "count_deliveries"}
sent = {"selection": measure, "depth": 0}
proposals = [*inventory, measure, {"measure": "Count"}, approved]
candidate = dict(
    correct, prepared=True, decision="model", proposals=proposals, execution=sent, validation=sent
)
decline = dict(status=200, checked=False, analytics=False, ms=4, answer="Please clarify.")


class BenchmarkTests(TestCase):
    def test_questions_exclude_scoring_keys_and_annotated_turns(self):
        labelled = dict(case, checks=[case], scope=["deliveries"], frozen="incorrect")
        prompts = benchmark["questions"]([labelled, dict(labelled, control="disabled")])
        prompt = dict(id=case["id"], turns=case["turns"])
        self.assertEqual(prompts, [prompt, dict(prompt, control="disabled")])

    def test_improvements_never_cancel_a_lost_answer(self):
        cases = [dict(case, id=k) for k in "ABC"]
        rows = dict(A=[decline], B=[candidate], C=[candidate])
        reference = dict(A="passed", B="withheld", C="withheld")
        result = benchmark["summarize"](cases, rows, reference, {})
        self.assertEqual(result["losses"], ["A"])
        self.assertEqual(result["gains"], ["B", "C"])
        with self.assertRaises(ValueError):
            benchmark["summarize"](cases, rows, {}, {})
        with self.assertRaises(ValueError):
            benchmark["summarize"](cases, {"A": [candidate]}, reference, {})

    def test_wrong_number_or_missing_review_cannot_pass(self):
        incorrect = dict(candidate, answer=candidate["answer"].replace("10", "9"))
        self.assertEqual(benchmark["classify"](case, [incorrect], []), "incorrect")
        for change in [
            dict(decision="recovered"),
            dict(decision=None),
            dict(proposals=proposals[:-1]),
            dict(prepared=False),
            dict(validation={}),
            dict(analytics=False),
            dict(execution=None),
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                benchmark["audit"](case, [dict(candidate, **change)], Counter())

    def test_evidence_inventory_and_revision_budget_are_audited(self):
        for items in [
            [*inventory, measure, {"measure": "invented"}, approved],
            [*inventory, measure, approved],
            [*inventory, measure, approved, approved, approved],
            [*inventory[:2], {"inspect": "absent"}, *proposals[3:]],
            [*inventory[:3], dict(inventory[3], rank="highest"), *proposals[4:]],
            [*inventory[:3], dict(inventory[3], status="late"), *proposals[4:]],
            [*inventory, {"2 kg": "preserve"}, *proposals[4:]],
            [*inventory, {"4 days": "lookback"}, *proposals[4:]],
            [{"purpose": "operation"}, *proposals],
        ]:
            with self.subTest(items=items), self.assertRaises(ValueError):
                benchmark["audit"](case, [dict(candidate, proposals=items)], Counter())

    def test_scope_must_match_last_review_and_retained_snapshot(self):
        audit = benchmark["audit"]
        turns = dict(case, turns=case["turns"] * 3)
        retry = dict(decline, retained=True, proposals=[{"reference": "dependent"}])
        submitted = dict(selection=dict(measure="refine", status="late"), depth=1)
        steps = [
            {"action": "report"},
            {"reference": "dependent"},
            {"scope": "reset"},
            {"focus": "Count"},
            {"relation": "continuation"},
            {"inspect": "Count"},
            dict(inventory[3], status="late"),
            submitted["selection"],
            {"status": "Count"},
            approved,
        ]
        accepted = dict(candidate, proposals=steps, execution=submitted, validation=submitted)
        audit(turns, [candidate, retry, accepted], Counter())
        for invalid in [decline, dict(retry, checked=True), dict(retry, analytics=True)]:
            with self.assertRaises(ValueError):
                audit(turns, [candidate, invalid, accepted], Counter())
        for wrong in [
            steps[:3] + steps[5:],
            steps[:-2] + [approved],
            steps[:4] + [{"relation": "independent"}] + steps[5:],
        ]:
            with self.assertRaises(ValueError):
                audit(turns, [candidate, retry, dict(accepted, proposals=wrong)], Counter())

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

    def test_quantitative_case_is_not_counted_as_an_unsupported_request(self):
        c = dict(id="U-refusal-1", turns=["unavailable"], expected=None)
        self.assertEqual(benchmark["classify"](c, [candidate], []), "incorrect")
        self.assertEqual(
            benchmark["classify"](c, [dict(decline, analytics=True)], []), "clarification quality"
        )
        self.assertEqual(benchmark["classify"](c, [decline], []), "passed")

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
