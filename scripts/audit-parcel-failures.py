"""Trace the first observable failure in each frozen case. Never imported by the app."""

import argparse
from collections import Counter
from pathlib import Path
import json
import runpy

bench = runpy.run_path(str(Path(__file__).with_name("benchmark-parcel-phase33.py")))
check = bench["CHECK"]


def first_bad(case, replies):
    """Use the original checks, including the older two-turn verification format."""
    if case.get("checks"):
        for i, (step, reply) in enumerate(zip(case["checks"], replies, strict=True)):
            if bench["trajectory"]({"checks": [step]}, [reply]) != "passed":
                return i
    elif len(replies) > 1:
        opening = replies[0]
        if case.get("first") is not None:
            if not check["analytics"](opening) or not check["numbers"](case["first"], opening["answer"]):
                return 0
        elif (
            check["analytics"](opening)
            or case.get("missing", "customer") not in opening["answer"].lower()
        ):
            return 0
    return len(replies) - 1


def stage(case, replies, index):
    # Triage by machine decisions, never by expected SQL or question wording.
    turn = replies[index]
    steps = turn["proposals"]
    if not steps:
        return "intercepted before inference"
    last = steps[-1]
    if case.get("control"):
        return "action classification"
    if {"reference": "dependent"} in steps and {"scope": "reset"} in steps:
        return "disputed reset"
    if last.get("reference") == "unclear":
        return "unresolved reference"
    # A preview can succeed but the evidence pass can still block execution.
    if "NO_SUPPORT" in last.values():
        return "missing evidence"
    origin = next(
        (
            r["execution"]["selection"]["measure"]
            for r in reversed(replies[:index])
            if r.get("execution") and r["execution"]["depth"] == 0
        ),
        None,
    )
    if turn.get("validation") and not turn.get("execution"):
        chosen = turn["validation"]["selection"]
        if (
            origin == "freight_quote"
            and chosen["measure"] == "refine"
            and any(
                role.partition("_")[0] in ("weight", "volume") and not role.endswith("_equal")
                for role in chosen.get("bindings", {}).values()
            )
        ):
            return "incompatible quote edit"
        return "incompatible proposal rejected"
    if origin == "warehouse_flow" and "prior_warehouse" in last:
        return "mandatory field offered for removal"
    if "coverage" in last:
        return "coverage " + last["coverage"]
    if "output" in last or last.get("measure") == "unsupported":
        return "output or measure declined"
    if any(k in last for k in ("action", "intent", "relation")):
        return "action classification"
    if turn.get("execution"):
        return "approved wrong scope or value" if turn.get("checked") else "approved wrong clarification"
    if any(k.startswith("prior_") for k in last):
        return "conflicting removal decisions"
    raise ValueError(f"Unclassified failure: {case['id']}")


def diagnose(cases, scores, previous, current):
    if set(previous) != set(scores) or set(current["outcomes"]) != set(scores):
        raise ValueError("Incomplete comparison")
    controls = json.loads(bench["CONTROL"].read_text())
    failures = {}
    for case in cases:
        k = case["id"]
        rs = previous[k]
        control = [{"answer": controls[k]}] if k in controls else []
        if bench["classify"](case, rs, control) != scores[k]:
            raise ValueError("Frozen outcome does not match trace for " + k)
        if scores[k] == "passed":
            continue
        i = first_bad(case, rs)
        failures[k] = dict(
            turn=i + 1, stage=stage(case, rs, i), baseline=scores[k], current=current["outcomes"][k]
        )
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path, help="Original Phase 3.3 queue directory")
    parser.add_argument("current", type=Path, help="Scored regression directory")
    args = parser.parse_args()
    cases, scores = bench["baseline"]()
    previous = {}
    for batch in ("regression", "unseen"):
        entries = check["load"](args.original / (batch + ".log"))["phase33", 1]
        if set(previous) & set(entries):
            raise ValueError("Duplicate frozen trace")
        previous.update(entries)
    current = json.loads((args.current / "results.json").read_text())
    rows = diagnose(cases, scores, previous, current)
    totals = Counter(f["stage"] for f in rows.values())
    fixed = Counter(f["stage"] for f in rows.values() if f["current"] == "passed")
    report = dict(first_failure=totals, recovered=fixed, scenarios=rows)
    (args.current / "diagnosis.json").write_text(json.dumps(report, indent=2) + "\n")
    print(totals, fixed)


if __name__ == "__main__":
    main()
