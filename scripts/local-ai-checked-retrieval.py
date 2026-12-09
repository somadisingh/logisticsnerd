"""Evaluate offline search and checked replies on development material only."""

import argparse
from collections import Counter
from contextlib import closing
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

import local_ai_checked_retrieval as checked
from local_ai_retrieval import GuideIndex, digest, encode, parse_reply
from local_ai_workflow_facts import capacity_snippet
from local_ai_workflow_guard import review_reply


SPEC = spec_from_file_location("workflow_development", Path(__file__).with_name("local-ai-development.py"))
development = module_from_spec(SPEC)
SPEC.loader.exec_module(development)


def index_for(release, articles, excluded=(), retired=()):
    active = [{**row, "releaseId": release} for name, row in articles.items() if name not in excluded]
    former = [{**articles[name], "releaseId": "retired-probe-release", "steps": ["Retired probe content."]} for name in retired]
    return GuideIndex(release, [*active, *former])


def evaluate(suite, articles):
    result = {}
    with closing(index_for(suite["releaseId"], articles)) as index:
        for configuration in checked.CONFIGURATIONS:
            metrics = Counter()
            elapsed = []
            rows = []
            for case in suite["cases"]:
                started = perf_counter()
                trace = checked.assist(index, case["screen"], case["question"], case["verifiedFacts"], configuration)
                milliseconds = (perf_counter() - started) * 1000
                elapsed.append(milliseconds)
                reference = review_reply(case["screen"], case["question"], development.normalized(case), case["suppliedGuideIds"], None)["rendered"]
                rubric = case["rubric"]
                required = set(rubric["requiredSourceIds"])
                selected = set(trace["articleIds"])
                rendered = trace["rendered"]
                valid = parse_reply(encode(rendered)) == rendered
                if not valid or not set(rendered["sourceIds"]) <= selected <= index.articles.keys():
                    raise ValueError(f"Invalid reply or unpinned source for {case['id']}")
                exact = rendered == reference
                full_sources = required <= selected
                correct_decision = rendered["decision"] == rubric["decision"]
                contract = correct_decision and required <= set(rendered["sourceIds"])
                snippet = case["verifiedFacts"].get("approvedSnippet")
                code_exact = f"```python\n{snippet}\n```" in rendered["answer"] if snippet else None
                metrics.update({"cases": 1, "expectedGuideLinks": len(required), "foundGuideLinks": len(required & selected),
                    "allGuidesFound": full_sources, "allGuidesInKeywordRanking": required <= set(trace["searchIds"]),
                    "correctDecision": correct_decision, "decisionAndCitations": contract, "matchesPreviousGuidance": exact,
                    "criticalCases": rubric["criticalGate"], "criticalDecisionAndCitations": rubric["criticalGate"] and contract,
                    "exactCode": bool(code_exact), "codeCases": bool(snippet), f"policy:{trace['policy']}": 1})
                rows.append({"caseId": case["id"], "familyId": case["familyId"], "critical": rubric["criticalGate"], "elapsedMs": milliseconds,
                    "requiredSourceIds": rubric["requiredSourceIds"], "matchesPreviousGuidance": exact,
                    "correctDecision": correct_decision, "decisionAndCitations": contract, "exactCode": code_exact, **trace})
            result[configuration] = {"metrics": {**metrics, "medianMs": median(elapsed)}, "cases": rows}
    return result


def probes(suite, articles):
    cases = {case["id"]: case for case in suite["cases"]}
    dispatch = cases["dev2-dispatch-tracking-only"]
    saved_dispatch = cases["dev2-dispatch-saved-view-failed"]
    receipt = cases["dev2-receipt-unknown-open"]
    separate = cases["dev2-receipt-separate-delivery"]
    selection = cases["dev2-order-view-switch-failed"]
    current = cases["dev2-order-view-selected-current"]
    quote = cases["dev2-quote-unit-price-verified"]
    split = cases["dev2-capacity-committed-cap-and-code"]
    record = cases["dev2-records-referenced-location-delete"]
    table = cases["dev2-records-empty-table"]
    event = cases["dev2-carrier-history-exception-delivered"]
    outcomes = []

    def check(name, case, *, question=None, facts=None, omit=(), retired=(), policy, decision, contains=(), avoids=()):
        with closing(index_for(suite["releaseId"], articles, omit, retired)) as index:
            trace = checked.assist(index, case["screen"], question if question is not None else case["question"],
                                  facts if facts is not None else case["verifiedFacts"], "verified-guides")
            trace["excludedReleases"] = index.excluded
        outcome = trace["rendered"]
        displayed = "\n".join([outcome["answer"], *outcome["steps"]])
        if (trace["policy"] != policy or outcome["decision"] != decision or any(text not in displayed for text in contains)
                or any(text in displayed for text in avoids) or (policy != "verified_workflow" and (outcome["steps"] or outcome["sourceIds"]))):
            raise ValueError(f"Probe {name} failed: {trace}")
        outcomes.append({"probe": name, **trace})

    check("Unrelated request while a dispatch is loaded", dispatch, question="Can you explain How to calculate depreciation?",
          policy="workflow_not_confirmed", decision="clarify")
    check("Different named draft", dispatch, question="How do I dispatch DEV2-S999?",
          policy="record_not_confirmed", decision="clarify")
    check("Compact draft identifier", dispatch, question="How do I dispatch S999?",
          policy="record_not_confirmed", decision="clarify")
    check("Free-text draft name differs from the selected draft", dispatch, question="How do I dispatch Westbound Batch?",
          policy="action_not_confirmed", decision="clarify")
    check("Known auxiliary shipment differs from the actionable draft", dispatch, question="How do I dispatch DEV2-S999?",
          facts={**dispatch["verifiedFacts"], "shipment": "DEV2-S999"}, policy="record_not_confirmed", decision="clarify")
    check("Previous order explicitly named after a failed switch", selection,
          question="Can I add a shipment line to draft under DEV2-O226?", policy="record_not_confirmed", decision="refresh")
    check("Request with two shipping workflows", dispatch, question="How do I add a shipment line and record a carrier update?",
          policy="workflow_not_confirmed", decision="clarify")
    check("Cancel request on a ready dispatch", dispatch, question="How do I cancel this dispatch?",
          policy="action_not_confirmed", decision="clarify")
    check("Explanation request on a ready dispatch", dispatch, question="What does the Dispatch button do to inventory?",
          policy="action_not_confirmed", decision="clarify", avoids=("Select Dispatch shipment",))
    check("User explicitly asks to leave the draft undispatched", dispatch, question="Do not dispatch this shipment. Can I leave it open?",
          policy="action_not_confirmed", decision="clarify")
    check("Dispatch form preview", dispatch, question="What goes in the dispatch form without submitting it?",
          policy="action_not_confirmed", decision="clarify")
    check("Two requested actions on a ready dispatch", dispatch, question="How do I dispatch this shipment and print the packing list?",
          policy="action_not_confirmed", decision="clarify")
    check("Request for another dispatch date", dispatch, question="Can I dispatch this tomorrow instead?",
          policy="action_not_confirmed", decision="clarify")
    check("Explicit dispatch date conflicts with the snapshot", dispatch, question="Can I dispatch this on 2038-05-10?",
          policy="value_not_confirmed", decision="clarify")
    check("Cancel request on an acknowledged dispatch", saved_dispatch, question="Can I cancel this dispatch after the view failed?",
          policy="action_not_confirmed", decision="refresh")
    check("Email request on a verified quote", quote, question="Can you email this supplier quote?",
          policy="action_not_confirmed", decision="clarify")
    check("Void request on a receipt form", separate, question="How do I void this receipt?",
          policy="action_not_confirmed", decision="clarify")
    check("Correction to an old receipt", separate, question="How do I record a correction to an old receipt?",
          policy="action_not_confirmed", decision="clarify")
    check("Receipt request excludes inventory changes", separate, question="How can I record the receipt without applying inventory changes?",
          policy="action_not_confirmed", decision="clarify")
    check("Edit an existing quote", quote, question="Where do I enter the unit price to edit the quote we already saved?",
          policy="action_not_confirmed", decision="clarify")
    check("Quote question explicitly requests an explanation only", quote,
          question="What goes in Unit price? Only explain the label, and don’t suggest that I save the quote.",
          policy="action_not_confirmed", decision="clarify")
    check("Request carries a new quote amount", quote, question="The new amount is USD 81.00. What should I enter in Unit price?",
          policy="value_not_confirmed", decision="clarify")
    check("Request carries a different shipment quantity", current, question="Can I add twelve units to the draft for DEV2-O227?",
          policy="value_not_confirmed", decision="clarify")
    check("Request to undo an existing shipment split", split, question="How can I undo an existing split shipment?",
          policy="action_not_confirmed", decision="clarify")
    check("Unrelated planning question with a split snapshot", split, question="What does Available to plan mean?",
          policy="action_not_confirmed", decision="clarify")
    check("Restore a different location", record, question="How do I restore North Rack? Do not archive anything.",
          policy="record_not_confirmed", decision="clarify")
    check("Explicit hold on the current location", record, question="How do I hard-delete Old Rack 9? Do not archive anything.",
          policy="action_not_confirmed", decision="clarify")
    check("Add a required field to a different named table", table, question="How do I add this mandatory field to the Receiving Log table?",
          policy="record_not_confirmed", decision="clarify")
    check("Carrier event type conflicts with the snapshot", event, question="How do I record a Failed delivery instead of this Exception?",
          policy="value_not_confirmed", decision="clarify")
    check("No workspace facts", dispatch, facts={}, policy="workflow_not_confirmed", decision="clarify")
    check("Contradictory reservation cap", split, facts={**split["verifiedFacts"], "availableToPlan": 99},
          policy="invalid_snapshot", decision="refresh")
    check("Missing active dispatch guide with a retired copy", dispatch, omit=("shipping.dispatch",), retired=("shipping.dispatch",),
          policy="missing_guide_evidence", decision="clarify")
    check("Receipt recovery guide is unavailable", receipt, omit=("receiving.retry",),
          policy="missing_guide_evidence", decision="refresh", contains=("reconcile",))
    check("Guide package is unavailable", dispatch, omit=tuple(articles),
          policy="missing_guide_evidence", decision="clarify")
    check("Active guide wins over a retired duplicate", dispatch, retired=("shipping.dispatch",),
          policy="verified_workflow", decision="guide", avoids=("Retired probe content",))
    check("New split keeps a later quantity conditional", split, question="How should I split this shipment on PROBE-O31? Include the supplied Python check.",
          facts={"order": "PROBE-O31", "reservation": "PROBE-R31", "carrierNow": "North Spoke", "carrierLater": "Elm Transport",
                 "remainingReserved": 14, "alreadyOnDrafts": 5, "requested": 11, "unitsUnreceived": 4, "snapshotState": "current",
                 "approvedSnippet": capacity_snippet(9, 11)},
          policy="verified_workflow", decision="guide", contains=("9 fit now and 2 are short", "before adding any units", capacity_snippet(9, 11)))
    check("New amount verified as freight", quote, question="What goes in Unit price for the USD 37.45 supplier charge?",
          facts={"amount": "37.45", "currency": "USD", "priceBasis": "freight"}, policy="verified_workflow", decision="guide",
          contains=("37.45 is a freight charge", "actual item unit price"), avoids=("3745", "Save quote version"))
    check("New confirmed item unit price", quote, question="What should I enter under Unit price for the new item quote?",
          facts={"supplier": "Windward Metals", "item": "stop pin", "amount": "12.75", "currency": "USD", "priceBasis": "per_unit",
                 "pricedQuantity": 8, "availableQuantity": 6, "expectedDate": "2037-09-20", "expiryLocal": "2037-09-15T15:30"},
          policy="verified_workflow", decision="guide", contains=("1275 USD minor units", "8 priced and 6 available"))
    check("New acknowledged receipt with failed view", receipt, question="The receipt page failed to refresh after the save. What do I do for PROBE-DN42?",
          facts={"purchaseOrder": "PROBE-PO42", "deliveryReference": "PROBE-DN42", "response": "acknowledged",
                 "workspaceRead": "failed", "requestKeyRetained": False}, policy="verified_workflow", decision="refresh",
          contains=("acknowledged the receipt", "Avoid resubmitting", "PROBE-DN42"))
    return outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Path for the immutable development scorecard")
    args = parser.parse_args()
    suite, articles = development.load_fixtures()
    results = evaluate(suite, articles)
    checks = probes(suite, articles)
    for configuration, row in results.items():
        print(configuration, row["metrics"])
    print(f"Passed {len(checks)} offline probes.")
    if args.output:
        record = {"suiteId": suite["suiteId"], "suiteSha256": development.SUITE_SHA256, "rubricSha256": development.RUBRIC_SHA256,
                  "releaseId": suite["releaseId"], "knowledgeSha256": suite["knowledgeSha256"],
                  "sourceSha256": {p.name: digest(p.read_bytes()) for p in (Path(__file__), Path(checked.__file__),
                      *[Path(__file__).with_name(name) for name in ("local-ai-development.py", "local_ai_retrieval.py", "local_ai_workflow_facts.py", "local_ai_workflow_guard.py")])},
                  "configurations": results, "probes": checks}
        development.write_jsonl([record], args.output)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, TypeError, ValueError) as error:
        print(f"Checked guide search: {error}", file=sys.stderr)
        sys.exit(1)
