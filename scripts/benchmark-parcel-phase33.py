"""Score the one active logistics planner against the frozen Phase 3.3 reference.

Only unlabelled prompts enter chat. The frozen scores remain independent of changes
to the application, model and benchmark runner.
"""

from contextlib import redirect_stdout
from datetime import date
import argparse
import hashlib
import io
import json
from pathlib import Path
import runpy
from collections import Counter
import sys

HERE = Path(__file__).resolve().parent
CHECK = runpy.run_path(str(HERE / "check-semantics.py"))
ANCHOR = date(2026, 12, 19)


def generated(filename, *args):
    saved = sys.argv
    try:
        sys.argv = [filename, *args]
        with redirect_stdout(io.StringIO()) as stream:
            runpy.run_path(str(HERE / filename))
        return json.loads(stream.getvalue())
    finally:
        sys.argv = saved


def cases(holdout=False):
    if holdout:
        return generated("parcel-planner-cases.py", "--holdout")
    known = json.loads((HERE / "parcel-regression.json").read_text())
    fresh = generated("parcel-planner-cases.py")
    result = known + fresh
    if len(known) != 83 or len(fresh) != 80 or len({c["id"] for c in result}) != 163:
        raise ValueError("Expected the full 83 + 80 comparison")
    return result


DEFAULTS = dict(calendar="default", group_by="none", rank="none", status="all")
REFERENCE = HERE.parent / "docs/parcel-phase33-results.json"
CONTROL = HERE / "parcel-guide-controls.json"


def baseline():
    for path, expected in (
        (REFERENCE, "221c1f5c4ea76ab62a06b216ac16622a42d16cd19840aef57a50e981b3393c12"),
        (CONTROL, "46eaee06cf09844a79910ac0f2eab84f16b48621006ad231b5ef12589d73c6d1"),
    ):
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Frozen reference changed: " + path.name)
    report = json.loads(REFERENCE.read_text())
    earlier = cases() + cases(True)
    for suite in (
        "parcel-phase-cases.py",
        "parcel-conversation-cases.py",
        "parcel-condition-cases.py",
        "parcel-phase31-cases.py",
        "parcel-phase32-cases.py",
        "parcel-phase32-reserved.py",
    ):
        earlier += generated(suite)
    fresh = generated("parcel-phase33-cases.py")
    scores = {}
    for name, batch in (("regression", earlier), ("unseen", fresh)):
        digest = hashlib.sha256(json.dumps(batch, sort_keys=True).encode()).hexdigest()
        if digest != report["freeze"]["inputs"][name + "-keys"]:
            raise ValueError("Changed reference scenarios or answer keys: " + name)
        for c in batch:
            scores[c["id"]] = report[name]["outcomes"][c["id"]]["phase33"]
    if len(scores) != len(earlier) + len(fresh):
        raise ValueError("Repeated scenario IDs")
    return earlier + fresh, scores


def questions(batch):
    return [{key: c[key] for key in ("id", "turns", "control") if key in c} for c in batch]


def application_baseline():
    """The smaller live comparison includes the original five and twelve new cases."""
    archive = REFERENCE.with_name("parcel-pre5-results.json").read_bytes()
    if (
        hashlib.sha256(archive).hexdigest()
        != "2cac691f21a4d19f9569413a283e4fc96c715c8c821c0392debc83a2fe8376a0"
    ):
        raise ValueError("Application comparison changed")
    report = json.loads(archive)
    reference = report["live_professor"] | report["live_new"]
    original = json.loads((HERE / "parcel-regression.json").read_text())
    batch = [case for case in original if case["id"] in report["live_professor"]]
    batch += generated("parcel-application-cases.py")
    if batch != [entry["case"] for entry in reference.values()]:
        raise ValueError("Changed application comparison scenarios or answer keys")
    return batch, {k: entry["frozen"]["outcome"] for k, entry in reference.items()}


def classify(c, replies, control):
    if len(replies) != len(c["turns"]):
        raise ValueError("Incomplete conversation")
    if any("could not verify this request" in r["answer"] for r in replies):
        return "error"
    if c.get("checks") or (c["id"].startswith("U-") and not c.get("control")):
        return trajectory(c, replies)
    ok = CHECK["score"](c, replies, ANCHOR)
    if c.get("control") == "guide":
        ok = ok and replies[-1]["answer"] == control[-1]["answer"]
    if c.get("control"):
        if c["control"] != "guide" and any(r.get("prepared") for r in replies):
            ok = False
        return "passed" if ok else "control"
    for r in replies:
        if r["status"] != 200:
            return "error"
    if ok:
        return "passed"
    # Separate numerical/scope failures from abstentions. A correct first
    # answer followed by a clarification still fails the conversation.
    if CHECK["analytics"](replies[-1]):
        return "incorrect"
    if len(replies) > 1 and CHECK["analytics"](replies[0]):
        if c.get("first") is None or not CHECK["numbers"](c["first"], replies[0]["answer"]):
            return "incorrect"
    if c["expected"] is None:
        return "clarification quality"
    return "withheld"


def trajectory(case, replies):
    """Score each step against explicit expectations, including intermediate corrections."""
    outcomes = set()
    for step, reply in zip(case.get("checks", [case]), replies, strict=True):
        if reply["status"] != 200 or not reply.get("answer"):
            outcomes.add("error")
        elif CHECK["analytics"](reply):
            if (
                step["expected"] is None
                or not CHECK["numbers"](step["expected"], reply["answer"])
                or not CHECK["scope_ok"](dict(step, turns=[]), reply, None)
                or (
                    "scope_parts" in step
                    and (
                        len(reply["answer"].splitlines()) < 2
                        or reply["answer"].splitlines()[-2].count(" · ") != step["scope_parts"] + 1
                    )
                )
            ):
                outcomes.add("incorrect")
        elif step["expected"] is not None:
            outcomes.add("withheld")
        elif (
            step.get("missing", "") not in reply["answer"].lower()
            or (step.get("parcel_response") and reply.get("label") != "Parcel demo")
            or reply.get("checked")
            or (not step.get("missing") and reply.get("analytics"))
        ):
            outcomes.add("clarification quality")
    return next(
        (
            failure
            for failure in ("error", "incorrect", "withheld", "clarification quality")
            if failure in outcomes
        ),
        "passed",
    )


def audit(case, replies, stats):
    """Require the actual submitted query to have a validated, grounded, approved plan."""
    depth = 0
    for text, r in zip(case["turns"], replies, strict=True):
        steps = r.get("proposals", [])
        if r.get("decision") not in (None, "model") or (
            CHECK["analytics"](r) and r.get("decision") != "model"
        ):
            raise ValueError("Invalid model provenance")
        if sum("verdict" in step for step in steps) > 2:
            raise ValueError("Exceeded revision budget")
        sent = r.get("execution")
        if r.get("retained"):
            if not depth or sent or r.get("analytics") or r.get("checked"):
                raise ValueError("Invalid recovery token")
            stats["preserved"] += 1
            continue
        if not sent:
            if r.get("analytics") or r.get("decision") == "model":
                raise ValueError("Untraced calculation")
            depth = 0
            continue
        if steps and "purpose" in steps[0]:
            if steps[0] != {"purpose": "analytics"}:
                raise ValueError("Unconfirmed analytical intent")
            steps = steps[1:]
        if not steps or "action" not in steps[0]:
            raise ValueError("Missing model action")
        if (
            not r["prepared"]
            or not r["analytics"]
            or sent != r["validation"]
            or steps[-1] != {"missing": "none", "verdict": "correct"}
            or (r.get("checked") and r.get("decision") != "model")
        ):
            raise ValueError("Unapproved query")
        selection = sent["selection"]
        edit = selection["measure"] == "refine"
        action = steps[0]["action"]
        scopes = [step["scope"] for step in steps if "scope" in step]
        focus = next((i for i, s in enumerate(steps) if "focus" in s), None)
        if focus is not None:
            if not depth or not steps[focus]["focus"] or steps[focus]["focus"] not in text:
                raise ValueError("Missing context evidence")
            if steps[focus + 1] != {"relation": "continuation" if edit else "independent"}:
                raise ValueError("Unresolved context dispute")
            scopes = ["amend" if edit else "reset"]
        elif scopes == ["reset"] and {"reference": "dependent"} in steps:
            raise ValueError("Blind reset without contextual review")
        if scopes and scopes[-1] != ("amend" if edit else "reset"):
            raise ValueError("Executed plan conflicts with the resolved scope")
        if action == "write":
            if not edit or steps[1:3] != [{"intent": "report edit"}, {"relation": "amendment"}]:
                raise ValueError("Unresolved write")
            stats["disputed edits"] += 1
        if edit:
            if not 0 < depth < 5 or sent["depth"] != depth:
                raise ValueError("Detached edit")
            if action != "write" and not (
                scopes == ["amend"] or (action != "report" and {"reference": "dependent"} in steps)
            ):
                raise ValueError("Missing amendment intent")
            stats["amendments"] += 1
        elif sent["depth"] or (
            depth
            and not (
                scopes == ["reset"] or (action == "report" and {"reference": "standalone"} in steps)
            )
        ):
            raise ValueError("Missing reset")
        depth = sent["depth"] + 1
        first = next((i for i, v in enumerate(steps) if "measure" in v), None)
        if first is None:
            raise ValueError("Missing model proposal")
        if not any(s.get("coverage") == "available" for s in steps[:first]) or not any(
            s.get("inspect") and s["inspect"] in text for s in steps[:first]
        ):
            raise ValueError("Missing inventory")
        inventory = next(s for s in steps[:first] if "coverage" in s)
        if any(inventory.get(k) != selection.get(k, DEFAULTS[k]) for k in ("status", "rank")):
            raise ValueError("Lost status or ranking")
        for decision in steps[steps.index(inventory) + 1 : first]:
            for literal, meaning in decision.items():
                role = selection.get("bindings", {}).get(literal)
                if not role or meaning not in ("preserve", "compare", "lookback", "transit"):
                    raise ValueError("Invalid quantity decision")
                if (meaning == "lookback" and role != "lookback") or (
                    meaning == "transit" and not role.startswith("transit_")
                ):
                    raise ValueError("Changed duration role")
        if selection.get("discard"):
            removals = [s for s in steps if any(k.startswith("prior_") for k in s)]
            quotes = [s["clearEvidence"] for s in steps if "clearEvidence" in s]
            if (
                not edit
                or not quotes
                or not removals
                or quotes[-1] == "NONE"
                or quotes[-1] not in text
                or set(selection["discard"])
                != {k[6:] for k, v in removals[-1].items() if v == "discard"}
            ):
                raise ValueError("Unsupported removal")
            stats["explicit removals"] += 1
        required = {k for k, v in DEFAULTS.items() if selection.get(k, v) != v}
        if not edit:
            required.add("measure")
        required.update(
            k
            for k, v in selection.get("bindings", {}).items()
            if v not in ("city", "warehouse", "customer", "shipper", "carrier")
        )
        i = len(steps) - 2
        while required:
            proof = steps[i]
            if (
                i <= first
                or not proof
                or not set(proof) <= required
                or any(
                    not quote or quote == "NO_SUPPORT" or quote not in text for quote in proof.values()
                )
            ):
                raise ValueError("Missing citations for " + case["id"])
            required.difference_update(proof)
            i -= 1
        stats["verified" if r.get("checked") else "pending"] += 1


def summarize(batch, rows, reference, controls):
    ids = {c["id"] for c in batch}
    if set(rows) != ids or ids != set(reference) or len(ids) != len(batch):
        raise ValueError("Missing, unexpected or duplicate cases")
    outcomes, stats = {}, Counter()
    for case in batch:
        key = case["id"]
        audit(case, rows[key], stats)
        guide = [{"answer": controls[key]}] if case.get("control") == "guide" else []
        outcomes[key] = classify(case, rows[key], guide)
    gains = [k for k in ids if outcomes[k] == "passed" and reference[k] != "passed"]
    losses = [k for k in ids if outcomes[k] != "passed" and reference[k] == "passed"]
    return dict(
        frozen=Counter(reference.values()),
        current=Counter(outcomes.values()),
        gains=sorted(gains),
        losses=sorted(losses),
        audit=stats,
        outcomes=outcomes,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "score"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--application", action="store_true", help="Run the 17 live comparison cases")
    args = parser.parse_args()
    batch, reference = application_baseline() if args.application else baseline()
    inputs = args.folder / "questions.json"
    if args.command == "prepare":
        args.folder.mkdir(exist_ok=True, parents=True)
        with inputs.open("x") as output:
            json.dump(questions(batch), output, indent=2, ensure_ascii=False)
        print("Prepared", len(batch), "scenarios")
        return
    if json.loads(inputs.read_text()) != questions(batch):
        raise ValueError("Question set changed")
    data = CHECK["load"](args.folder / "run.log")
    if set(data) != {("phase33", 1)}:
        raise ValueError("Expected exactly one run of the active planner")
    rows = data["phase33", 1]
    report = summarize(batch, rows, reference, json.loads(CONTROL.read_text()))
    report["recorded_calls"] = sum(r.get("cache", 0) for rs in rows.values() for r in rs)
    (args.folder / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Frozen", report["frozen"], "Current", report["current"])
    print("Gains", len(report["gains"]), "Losses", len(report["losses"]))
    if report["losses"] or set(report["current"]) - {"passed", "withheld"}:
        raise SystemExit("Regression or accuracy criteria failed. Review results.json.")


if __name__ == "__main__":
    main()
