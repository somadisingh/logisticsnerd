"""Compare selected workflow guidance with safe free-text search on development cases."""

import argparse
from collections import Counter
from contextlib import closing
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

import local_ai_checked_retrieval as checked
import local_ai_confirmed_guidance as confirmed
from local_ai_retrieval import digest


SPEC = spec_from_file_location("checked_benchmark", Path(__file__).with_name("local-ai-checked-retrieval.py"))
benchmark = module_from_spec(SPEC)
SPEC.loader.exec_module(benchmark)
development = benchmark.development


def simulated_selection(case, *, workflow=None):
    # Test-only stand-in for a caller presenting an explicit workflow and
    # record choice. Runtime search does not create its own confirmation.
    compatible = checked.snapshot_workflows(case["screen"], development.normalized(case))
    if len(compatible) != 1:
        raise ValueError(f"The selected development workflow is ambiguous for {case['id']}")
    return confirmed.WorkflowSelection.bind(case["screen"], workflow or compatible[0], case["question"], case["verifiedFacts"])


def run(suite, articles):
    metrics = Counter()
    rows = []
    cases = {case["id"].removeprefix("dev2-"): case for case in suite["cases"]}
    probes = []
    with closing(benchmark.index_for(suite["releaseId"], articles)) as index:
        for case in suite["cases"]:
            args = (index, case["screen"], case["question"], case["verifiedFacts"])
            selected = confirmed.assist(*args, selection=simulated_selection(case))
            unselected = confirmed.assist(*args)
            reference = checked.assist(*args, "verified-guides")
            required = set(case["rubric"]["requiredSourceIds"])
            actual = selected["rendered"]
            complete_contract = actual["decision"] == case["rubric"]["decision"] and required <= set(actual["sourceIds"])
            snippet = case["verifiedFacts"].get("approvedSnippet")
            code_exact = bool(snippet and f"```python\n{snippet}\n```" in actual["answer"])
            metrics.update({"cases": 1, "confirmedDecisionAndCitations": complete_contract,
                "criticalCases": case["rubric"]["criticalGate"], "criticalConfirmedDecisionAndCitations": case["rubric"]["criticalGate"] and complete_contract,
                "exactCode": code_exact, "codeCases": bool(snippet), "unconfirmedWithoutSteps": not unselected["rendered"]["steps"]})
            if (selected["selectionState"] != "matched" or selected["rendered"] != reference["rendered"]
                    or unselected["rendered"]["steps"] or unselected["rendered"]["sourceIds"] or unselected["dependencyIds"]):
                raise ValueError(f"The explicit workflow selection boundary failed for {case['id']}")
            rows.append({"caseId": case["id"], "selected": selected, "unselected": unselected})

        def probe(name, case_id, *, question=None, facts=None, selection=None, expected="selection_required"):
            case = cases[case_id]
            result = confirmed.assist(index, case["screen"], question if question is not None else case["question"],
                                      facts if facts is not None else case["verifiedFacts"], selection=selection)
            outcome = result["rendered"]
            if (result["selectionState"] != expected or outcome["decision"] not in {"clarify", "refresh"}
                    or outcome["steps"] or outcome["sourceIds"] or result["dependencyIds"]):
                raise ValueError(f"Probe {name} failed: {result}")
            probes.append({"probe": name, **result})

        for name, case, question in (
            ("Keep the draft until pickup", "dispatch-tracking-only", "I need this to remain a draft until pickup. What goes in the dispatch form?"),
            ("Carrier changed", "dispatch-tracking-only", "Sunrise Courier took over the collection. What goes in the dispatch form?"),
            ("Dollar amount changed", "quote-unit-price-verified", "Can I enter $80.50 in Unit price for this quote?"),
            ("Receipt quantity changed", "receipt-separate-delivery", "Can I record the delivery for 4 cartons?"),
            ("Different purchase line", "receipt-separate-delivery", "Can I record the delivery for purchase line #999?"),
            ("Quantity after draft reference", "order-view-selected-current", "How can I add a shipment line for 15 units?"),
            ("Different split quantities", "capacity-committed-cap-and-code", "Can I split this shipment with 2 units now and 7 later?"),
            ("Optional field request", "records-empty-table", "Can I add this as an optional field?"),
            ("Carrier event time changed", "carrier-history-exception-delivered", "Can I record the carrier update for 2 PM?"),
            ("Unquoted new draft name", "dispatch-tracking-only", "What goes in the dispatch form for Westbound Batch?"),
        ):
            probe(name, case, question=question)
        dispatch = cases["dispatch-tracking-only"]
        selection = simulated_selection(dispatch)
        probe("Question changed after selection", "dispatch-tracking-only", selection=selection,
              question="Sunrise Courier took over the collection. What goes in the dispatch form?", expected="selection_changed")
        probe("Snapshot changed after selection", "dispatch-tracking-only", selection=selection,
              facts={**dispatch["verifiedFacts"], "dispatchDate": "2038-05-10"}, expected="selection_changed")
        probe("Selection for a different workflow", "dispatch-tracking-only", selection=simulated_selection(dispatch, workflow="shipment-plan"),
              expected="selection_changed")
        probe("Untrusted selection-shaped input", "dispatch-tracking-only", selection=vars(selection), expected="selection_changed")

    selected_case = cases["dispatch-tracking-only"]
    with closing(benchmark.index_for(suite["releaseId"], articles, ("shipping.dispatch",), ("shipping.dispatch",))) as index:
        result = confirmed.assist(index, selected_case["screen"], selected_case["question"], selected_case["verifiedFacts"],
                                  selection=simulated_selection(selected_case))
        if (result["selectionState"] != "matched" or result["policy"] != "missing_guide_evidence" or result["rendered"]["steps"]
                or "shipping.dispatch" in result["articleIds"]):
            raise ValueError("A matching selection should still require the current dispatch guide")
        probes.append({"probe": "Missing active guide after selection", **result})
    return metrics, rows, probes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    suite, articles = development.load_fixtures()
    metrics, rows, probes = run(suite, articles)
    print(dict(metrics))
    print(f"Passed {len(probes)} selection-boundary probes.")
    if args.output:
        source_paths = (Path(__file__), Path(confirmed.__file__), Path(checked.__file__), Path(benchmark.__file__),
                        Path(development.__file__), *[Path(__file__).with_name(name) for name in
                            ("local_ai_retrieval.py", "local_ai_workflow_facts.py", "local_ai_workflow_guard.py")])
        development.write_jsonl([{"suiteSha256": development.SUITE_SHA256, "rubricSha256": development.RUBRIC_SHA256,
            "knowledgeSha256": suite["knowledgeSha256"], "sourceSha256": {p.name: digest(p.read_bytes()) for p in source_paths},
            "metrics": dict(metrics), "cases": rows, "probes": probes}], args.output)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, TypeError, ValueError) as error:
        print(f"Confirmed workflow guidance: {error}", file=sys.stderr)
        sys.exit(1)
