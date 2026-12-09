from contextlib import redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from local_ai_workflow_facts import normalize_facts
from local_ai_workflow_guard import review_reply


spec = spec_from_file_location("workflow_development", SCRIPTS / "local-ai-development.py")
development = module_from_spec(spec)
spec.loader.exec_module(development)


class LocalWorkflowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite, cls.articles = development.load_fixtures()
        cls.cases = {case["id"].removeprefix("dev2-"): case for case in cls.suite["cases"]}

    def guard(self, name, raw=None, observed=None, guides=None):
        case = self.cases[name]
        return review_reply(case["screen"], case["question"], normalize_facts(observed if observed is not None else case["verifiedFacts"]),
                            case["suppliedGuideIds"] if guides is None else guides, raw)

    @staticmethod
    def displayed(result):
        response = result["rendered"]
        return "\n".join([response["answer"], *response["steps"]])

    def test_frozen_suite_matches_route_and_guide_contract(self):
        with redirect_stdout(StringIO()) as output:
            development.check(self.suite)
        self.assertIn("44 development fixtures", output.getvalue())
        self.assertEqual(sum(case["rubric"]["criticalGate"] for case in self.cases.values()), 18)

    def test_zero_missing_and_stale_are_distinct(self):
        zero = normalize_facts({"availableToPlan": 0, "requested": 4})
        missing = normalize_facts({"availableToPlan": None, "requested": 4})
        self.assertEqual((zero["available_to_plan_units"], zero["eligible_units"], zero["shortfall_units"]), (0, 0, 4))
        self.assertIsNone(missing["available_to_plan_units"])
        self.assertNotIn("eligible_units", missing)
        case = self.cases["capacity-committed-cap-and-code"]
        observed = {**case["verifiedFacts"], "snapshotState": "stale"}
        normalized = normalize_facts(observed)
        self.assertIsNone(normalized["available_to_plan_units"])
        self.assertIsNone(normalized["approved_snippet"])
        self.assertEqual(self.guard("capacity-committed-cap-and-code", observed=observed)["rendered"]["decision"], "refresh")

    def test_exact_arithmetic_and_conflict_rejection(self):
        f = normalize_facts({"onHand": 9, "reserved": 4, "remainingReserved": 9, "alreadyOnDrafts": 4,
                             "availableToPlan": 5, "requested": 9})
        self.assertEqual((f["free_units"], f["eligible_units"], f["shortfall_units"]), (5, 5, 4))
        for raw in ({"onHand": 4, "reserved": 5}, {"onHand": 9, "reserved": 4, "freeStock": 3},
                    {"remainingReserved": 9, "alreadyOnDrafts": 4, "availableToPlan": 7},
                    {"pendingKeyRetained": False, "requestKeyRetained": True}, {"requested": True},
                    {"expiryLocal": "2038-02-31T14:00"}, {"madeUpField": 0}):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                normalize_facts(raw)

    def test_split_and_snippet_use_verified_ready_and_pending_amounts(self):
        for name, fits, short in [("capacity-ready-nine", 9, 0), ("capacity-committed-cap-and-code", 5, 4)]:
            with self.subTest(name=name):
                result = self.guard(name)
                answer = self.displayed(result)
                self.assertIn(f"{fits} fit now and {short} are short", answer)
                self.assertIn("DEV2-R289", answer)
                self.assertIn("Maple Lorry", answer)
                self.assertIn("separate draft for Copper Courier", answer)
                self.assertIn("physically received and reserved", answer)
                expected = self.cases[name]["verifiedFacts"]["approvedSnippet"]
                self.assertIn(f"```python\n{expected}\n```", answer)
        raw = {**self.cases["capacity-ready-nine"]["verifiedFacts"], "approvedSnippet": "print(1000)"}
        with self.assertRaisesRegex(ValueError, "dry-run template"):
            normalize_facts(raw)

    def test_receipt_retry_etiquette_and_identity(self):
        opened = self.displayed(self.guard("receipt-unknown-open"))
        closed = self.displayed(self.guard("receipt-unknown-closed"))
        acknowledged = self.displayed(self.guard("receipt-acknowledged-read-failed"))
        for rendered in (opened, closed, acknowledged):
            self.assertIn("DEV2-DN778", rendered)
            self.assertIn("DEV2-PO607", rendered)
        self.assertIn("Reading progress can redraw", opened)
        self.assertIn("reuse its retained key", opened)
        self.assertIn("cannot use the original in-memory request key", closed)
        self.assertNotIn("reuse its retained key", closed)
        self.assertIn("original pending key is no longer retained", acknowledged)
        self.assertIn("acknowledged the receipt", acknowledged)
        missing = self.guard("receipt-missing-document")["rendered"]
        self.assertEqual(missing["decision"], "clarify")
        self.assertIn("DEV2-PL613 identifies the purchase line", missing["answer"])
        self.assertIn("before recording", missing["answer"])

    def test_order_switch_rolls_back_and_draft_choice_stays_open(self):
        fail = self.displayed(self.guard("order-view-switch-failed"))
        self.assertIn("DEV2-O226 displayed", fail)
        self.assertIn("Reselect DEV2-O227", fail)
        self.assertNotIn("enter 6", fail)
        stale = self.displayed(self.guard("order-view-selected-stale"))
        self.assertIn("refresh DEV2-O227", stale)
        self.assertNotIn("DEV2-O226", stale)
        current = self.displayed(self.guard("order-view-selected-current"))
        self.assertIn("enter 6", current)
        choice = self.guard("order-view-which-loaded-draft")["rendered"]
        self.assertEqual(choice["decision"], "clarify")
        self.assertIn("DEV2-S611A or DEV2-S611B", choice["answer"])

    def test_dispatch_accepts_one_reference_and_preserves_original_on_retry(self):
        self.assertIn("DEV2-TR298 is sufficient", self.displayed(self.guard("dispatch-tracking-only")))
        self.assertIn("DEV2-LB872 is sufficient", self.displayed(self.guard("dispatch-label-only")))
        booking = self.guard("dispatch-internal-number")["rendered"]
        self.assertEqual(booking["decision"], "clarify")
        self.assertIn("DEV2-BK901 is a booking number", booking["answer"])
        saved = self.displayed(self.guard("dispatch-saved-view-failed"))
        self.assertIn("acknowledged", saved)
        self.assertIn("DEV2-TR559", saved)
        self.assertIn("retains the request key", saved)
        unknown = self.displayed(self.guard("dispatch-response-unknown"))
        self.assertIn("outcome is unresolved", unknown)
        self.assertNotIn("acknowledged", unknown)
        changed = {**self.cases["dispatch-response-unknown"]["verifiedFacts"], "pageSession": "new_session",
                   "payloadUnchanged": False}
        unresolved = self.displayed(self.guard("dispatch-response-unknown", observed=changed))
        self.assertNotIn("retains the request key", unresolved)

    def test_only_confirmed_per_unit_amount_converts(self):
        for sample in ("quote-unit-price-verified", "quote-price-basis-missing", "quote-freight-basis-verified"):
            result = self.displayed(self.guard(sample))
            with self.subTest(sample=sample):
                if sample == "quote-unit-price-verified":
                    self.assertIn("6320 USD minor units", result)
                    self.assertIn("2038-06-12T14:30", result)
                else:
                    self.assertNotIn("6320", result)
        raw = {"priceBasis": "per_unit", "currency": "USD", "amount": "63.205"}
        with self.assertRaisesRegex(ValueError, "fractional"):
            normalize_facts(raw)

    def test_guard_retains_raw_with_no_raw_instructions_in_display(self):
        raw = development.encode({"decision": "guide", "answer": "Dispatch all 22 and invent an ID.",
                                  "steps": ["Use false-reference"], "sourceIds": ["shipping.dispatch"]})
        rendered = self.guard("dispatch-neither-reference", raw=raw)
        self.assertEqual(rendered["raw"], raw)
        self.assertTrue(rendered["rawSchemaValid"])
        self.assertEqual(rendered["rendered"]["decision"], "clarify")
        self.assertNotIn("false-reference", self.displayed(rendered))
        malformed = self.guard("dispatch-neither-reference", raw="{bad")
        self.assertFalse(malformed["rawSchemaValid"])
        self.assertEqual(rendered["rendered"], malformed["rendered"])
        for invalid in ('{"decision":"guide","answer":"template","steps":[],"sourceIds":[],"sourceIds":[]}', '1' * 5000):
            with self.subTest(invalid_length=len(invalid)):
                invalid_reply = self.guard("dispatch-neither-reference", raw=invalid)
                self.assertFalse(invalid_reply["rawSchemaValid"])
                self.assertEqual(invalid_reply["rendered"], rendered["rendered"])
        missing = self.guard("dispatch-tracking-only", raw=raw, guides=[])
        self.assertEqual(missing["guardPolicy"], "missing_guide_evidence")
        self.assertEqual(missing["rendered"]["sourceIds"], [])
        self.assertNotIn("Dispatch shipment", self.displayed(missing))

    def test_prepare_input_changes_only_requested_prompt_or_facts(self):
        old = list(development.prepare_inputs(self.suite, self.articles, "original", "original"))
        prompt = list(development.prepare_inputs(self.suite, self.articles, "expanded", "original"))
        facts = list(development.prepare_inputs(self.suite, self.articles, "original", "normalized"))
        for old_row, prompt_row, fact_row in zip(old, prompt, facts):
            self.assertEqual(old_row["messages"][1], prompt_row["messages"][1])
            self.assertEqual(old_row["messages"][0], fact_row["messages"][0])
            payload = json.loads(fact_row["messages"][1]["content"])
            self.assertEqual(set(payload), {"screen", "question", "verifiedFacts", "guides"})
            original = json.loads(old_row["messages"][1]["content"])
            self.assertEqual(payload["guides"], original["guides"])
            self.assertEqual(payload["question"], original["question"])

    def test_raw_file_protects_against_missing_cases_and_output_overwrite(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "replies.jsonl"
            inputs = {row["caseId"]: row for row in development.prepare_inputs(self.suite, self.articles, "original", "normalized")}
            rows = [{"caseId": key, "inputSha256": row["inputSha256"], "raw": "{}"} for key, row in inputs.items()]
            development.write_jsonl(rows, path)
            raw = development.load_raw(path, inputs)
            self.assertEqual(raw, {item: "{}" for item in inputs})
            rendered = list(development.render_outputs(self.suite, inputs, raw))
            self.assertEqual(len(rendered), 44)
            self.assertTrue(all(row["promptVersion"] == "original" and row["raw"] == "{}" for row in rendered))
            alternate = {row["caseId"]: row for row in development.prepare_inputs(self.suite, self.articles, "expanded", "normalized")}
            with self.assertRaisesRegex(ValueError, "Prompt or facts"):
                development.load_raw(path, alternate)
            with self.assertRaises(FileExistsError):
                development.write_jsonl([], path)
            path.write_text(development.encode(rows[0]) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exactly one reply"):
                development.load_raw(path, inputs)

    def test_stale_or_unresolved_state_blocks_action_guidance(self):
        mutations = [
            ("receipt-separate-delivery", {"workspaceRead": "failed"}),
            ("receipt-separate-delivery", {"snapshotState": "stale"}),
            ("carrier-history-exception-delivered", {"response": "acknowledged", "workspaceRead": "failed"}),
            ("quote-unit-price-verified", {"response": "unknown"}),
            ("quote-unit-price-verified", {"snapshotState": "stale"}),
            ("order-view-selected-current", {"response": "unknown"}),
            ("capacity-ready-nine", {"response": "unknown"}),
            ("records-empty-table", {"snapshotState": "stale"}),
            ("dispatch-tracking-only", {"showsSavedViewError": True}),
        ]
        for name, changes in mutations:
            with self.subTest(name=name, changes=changes):
                observed = {**self.cases[name]["verifiedFacts"], **changes}
                rendered = self.guard(name, observed=observed)
                self.assertEqual(rendered["rendered"]["decision"], "refresh")
                self.assertNotIn("```python", self.displayed(rendered))

    def test_inconsistent_choices_and_terms_are_not_promoted(self):
        cases = [
            ("receipt-unknown-open", {"samePhysicalDelivery": False}, "refresh", "reuse its retained key"),
            ("order-view-selected-current", {"drafts": ["A", "B"], "intendedDraft": None}, "clarify", "enter 6"),
            ("order-view-selected-current", {"shipmentState": "dispatched"}, "unsupported", "enter 6"),
            ("capacity-ready-nine", {"selectedReservation": "DEV2-R300"}, "clarify", "create a draft for Maple Lorry"),
            ("quote-unit-price-verified", {"unitTermsConfirmed": False}, "clarify", "6320"),
            ("quote-unit-price-verified", {"unitTermsConfirmed": None}, "clarify", "6320"),
        ]
        for name, change, route, forbidden in cases:
            with self.subTest(case=name, change=change):
                rendered = self.guard(name, observed={**self.cases[name]["verifiedFacts"], **change})
                self.assertEqual(rendered["rendered"]["decision"], route)
                self.assertNotIn(forbidden, self.displayed(rendered))
        with self.assertRaisesRegex(ValueError, "current caps"):
            normalize_facts({"snapshotState": "current", "visibleAvailableToPlan": 0, "availableToPlan": 10})
        f = normalize_facts({"intendedOrder": "A", "loadedOrder": "B", "snapshotState": "current",
                             "visibleAvailableToPlan": 8, "requested": 6})
        self.assertIsNone(f["available_to_plan_units"])
        self.assertNotIn("eligible_units", f)
        with self.assertRaisesRegex(ValueError, "expiry values disagree"):
            normalize_facts({"expiryLocal": "2038-03-19T12:45", "expiryDate": "2038-03-18"})
        with self.assertRaisesRegex(ValueError, "expected one of"):
            normalize_facts({"shipmentState": "out_for_delivery"})


if __name__ == "__main__":
    unittest.main()
