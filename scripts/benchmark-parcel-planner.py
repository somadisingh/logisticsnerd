"""Paired release gate. Only sandboxed demo chat receives each question, never its key."""

from collections import Counter, defaultdict
from contextlib import redirect_stdout
from datetime import date
import argparse
import hashlib
import io
import json
from pathlib import Path
import runpy
from statistics import median, quantiles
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


def family(c):
    if c["id"].startswith(("N-", "T-", "U-", "V-", "W-")):
        return c["id"].split("-")[1]
    return "known numeric" if c["expected"] is not None else "known unsupported"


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


def audit(case, replies, counts):
    prior_approved = False
    for text, reply in zip(case["turns"], replies, strict=True):
        if reply.get("decision") not in ("model", None):
            raise ValueError("Unexpected decision")
        if CHECK["analytics"](reply) and reply.get("decision") != "model":
            raise ValueError("A checked answer lacks a model decision")
        proposals = reply.get("proposals", [])
        counts["model passes"] += len(proposals)
        counts["catalog lookups"] += int(bool(reply.get("prepared")))
        reviews = [p for p in proposals if isinstance(p, dict) and "verdict" in p]
        if len(reviews) > 2:
            raise ValueError("Exceeded the revision budget")
        counts["second reviews"] += int(len(reviews) == 2)
        if reply.get("decision") == "model" and not reply.get("analytics"):
            raise ValueError("Missing execution trace")
        if reply.get("retained"):
            if (
                not prior_approved
                or reply.get("analytics")
                or reply.get("checked")
                or not proposals
                or proposals[0] != {"reference": "dependent"}
            ):
                raise ValueError("Invalid retry state")
            counts["retained snapshots"] += 1
            continue
        if not reply.get("analytics"):
            prior_approved = False
            continue
        if (
            not reply.get("prepared")
            or len(proposals) < 3
            or not reviews
            or proposals[-1] != {"missing": "none", "verdict": "correct"}
        ):
            raise ValueError("A selection was submitted without final approval")
        # There can be several evidence batches for long utterances. A quote
        # is checked independently of the planner's own schema enforcement.
        i = len(proposals) - 2
        while i >= 0 and isinstance(proposals[i], dict) and "measure" not in proposals[i]:
            i -= 1
        # A follow-up cites only the delta. Its measure must trace to an
        # approved earlier operation and a model decision to keep that scope.
        # Accept both archived traces and the new blind reference/inventory passes.
        amend = proposals[0] in ({"action": "amend"}, {"reference": "dependent"})
        inventory = "output" in proposals[0] or "reference" in proposals[0]
        offset = int(proposals[0] == {"reference": "standalone"})
        if inventory:
            if (
                len(proposals) < offset + 5
                or (not amend and not proposals[offset].get("output"))
                or proposals[offset].get("output")
                in ("guide", "unavailable", "continue previous request")
                or not proposals[offset + 1].get("inspect")
                or proposals[offset + 1]["inspect"] not in text
                or proposals[offset + 2].get("coverage") != "available"
                or not {"status", "rank"}.issubset(proposals[offset + 2])
            ):
                raise ValueError("Missing independent condition check")
            counts["inventoried turns"] += 1
        if amend:
            if not prior_approved or i < 1 or proposals[i].get("measure") != "refine":
                raise ValueError("Unverified inherited measure")
            position = i
            i += 1
        else:
            position = i - 1
        if position >= 0 and set(proposals[position]) == {"output"}:
            if proposals[position]["output"] == "unavailable":
                raise ValueError("Unresolved output type")
            position -= 1
        if position < 0 or not proposals[position].get("measure"):
            raise ValueError("A result was submitted without evidence")
        decision = proposals[position]
        if inventory:
            if position < offset + 3:
                raise ValueError("Selection preceded inventory")
            scope = dict(proposals[offset + 2])
            for extra in proposals[offset + 3 : position]:
                if "measure" in extra:
                    break
                if not extra or not set(extra.values()) <= {
                    "lookback",
                    "transit",
                    "preserve",
                    "compare",
                }:
                    raise ValueError("Invalid quantity check")
                if any(scope.get(key) == "lookback" for key in extra):
                    raise ValueError("Reporting window cannot become a comparison")
                scope.update(extra)
            for field, choice in scope.items():
                if field in ("status", "rank"):
                    if decision.get(field, {"rank": "none", "status": "all"}[field]) != choice:
                        raise ValueError("Lost categorical constraint")
                elif field != "coverage":
                    role = decision.get(field, "")
                    if not (
                        (choice == "transit" and role.startswith("transit_"))
                        or (choice == "lookback" and role == "lookback")
                        or (choice == "preserve" and role == "same_bound")
                        or (choice == "compare" and role and role != "same_bound")
                    ):
                        raise ValueError("Lost quantitative role")
        evidence = {k: v for obj in proposals[i:-1] for k, v in obj.items()}
        defaults = {"calendar": "default", "status": "all", "rank": "none", "group_by": "none"}
        required = {k for k, v in decision.items() if v != defaults.get(k)}
        if amend:
            required.discard("measure")
        elif decision["measure"] == "refine":
            raise ValueError("Unapproved continuation")
        if set(evidence) != required or any(not v or v not in text for v in evidence.values()):
            raise ValueError("Missing or invented evidence")
        prior_approved = True
        counts["verified turns" if reply.get("decision") else "pending turns"] += 1


def summarize(
    inputs,
    candidate,
    controls,
    references=None,
    partial=False,
    *,
    reference_labels=("historical", "model"),
):
    keys = {c["id"]: c for c in inputs}
    if len(keys) != len(inputs) or not inputs:
        raise ValueError("Empty or duplicate cases")
    if not partial:
        if set(keys) != set(candidate) or set(keys) != set(
            references if references is not None else controls
        ):
            raise ValueError("Incomplete pairs")
    labels = list(reference_labels) if references is not None else ["model"]
    report = {
        "date": str(ANCHOR),
        "groups": {},
        "versus": {label: {"lost": [], "gained": []} for label in labels},
        "outcomes": {},
    }
    timings = defaultdict(list)
    totals = defaultdict(Counter)
    groups = defaultdict(lambda: defaultdict(Counter))
    seen = Counter()
    for key, c in keys.items():
        if key not in candidate or (
            (references is None or c.get("control") == "guide") and key not in controls
        ):
            if partial:
                continue
            raise ValueError("Missing control " + key)
        reference = controls.get(key, [])
        outcomes = (
            dict(zip(labels, references[key], strict=True))
            if references is not None
            else {"model": classify(c, reference, reference)}
        )
        replies = candidate[key]
        outcomes["evidence"] = classify(c, replies, reference)
        audit(c, replies, seen)
        report["outcomes"][key] = outcomes
        for label, outcome in outcomes.items():
            groups[family(c)][label][outcome] += 1
            totals[label][outcome] += 1
        for label in labels:
            if outcomes[label] == "passed" and outcomes["evidence"] != "passed":
                report["versus"][label]["lost"].append(key)
            if outcomes[label] != "passed" and outcomes["evidence"] == "passed":
                report["versus"][label]["gained"].append(key)
        if c["expected"] is not None:
            timings["evidence"].extend(r["ms"] for r in replies)
            if references is None:
                timings["model"].extend(r["ms"] for r in reference)
    report.update(groups=groups, totals=totals, diagnostics=seen)
    report["response_ms"] = {
        k: dict(median=median(v), p95=round(quantiles(v, n=20, method="inclusive")[18]), turns=len(v))
        for k, v in timings.items()
        if len(v) > 1
    }
    report["eligible"] = bool(
        not partial
        and not any(d["lost"] for d in report["versus"].values())
        and not any(
            totals["evidence"][k] for k in ["incorrect", "error", "control", "clarification quality"]
        )
    )
    return report


def compare(inputs, path, partial=False):
    runs = CHECK["load"](path)
    if set(runs) != {("model", 1), ("evidence", 1)}:
        raise ValueError("Require one paired run of both arms")
    return summarize(inputs, runs["evidence", 1], runs["model", 1], partial=partial)


def suite():
    history = cases() + cases(True)
    reference = json.loads((HERE / "parcel-reference-scores.json").read_text())
    if (
        reference["columns"] != ["historical", "model"]
        or hashlib.sha256(json.dumps(history, sort_keys=True).encode()).hexdigest()
        != reference["cases_sha256"]
    ):
        raise ValueError("Historical reference changed")
    fresh = generated("parcel-phase-cases.py")
    if len(fresh) != 81 or len({tuple(c["turns"]) for c in history + fresh}) != 284:
        raise ValueError("Missing or repeated scenario")
    return history, fresh, reference["scores"]


def conversation_suite():
    batch = generated("parcel-conversation-cases.py")
    if (
        len(batch) != 18
        or sum(len(c["turns"]) for c in batch) != 38
        or len(set(tuple(c["turns"]) for c in batch)) != 18
    ):
        raise ValueError("Missing or repeated conversation")
    return batch


def evaluate(logs, partial=False, *, replay=None, conversations=None):
    history, fresh, scores = suite()
    runs = defaultdict(dict)
    for path in logs:
        for (mode, iteration), rows in CHECK["load"](path).items():
            if mode not in ("model", "evidence") or iteration != 1 or rows.keys() & runs[mode].keys():
                raise ValueError("Unexpected or duplicate run")
            runs[mode].update(rows)
    ids = {c["id"] for c in history + fresh}
    if any(set(rows) - ids for rows in runs.values()):
        raise ValueError("Unexpected scenario")
    if replay:
        # Only a context-only change can reuse the single-turn results. Require
        # every multi-turn case to be rerun, including all previous failures.
        planned = {c["id"] for c in history + fresh if len(c["turns"]) > 1}
        rerun = CHECK["load"](replay)
        if (
            set(rerun) != {("evidence", 1)}
            or set(rerun["evidence", 1]) != planned
            or set(runs["evidence"]) != ids
        ):
            raise ValueError(
                "A conversation replay needs all original cases and all rerun conversations"
            )
        runs["evidence"].update(rerun["evidence", 1])
    report = {}
    for name, batch, reference in [("regression", history, scores), ("fresh", fresh, None)]:
        keys = {c["id"] for c in batch}

        def subset(mode):
            return {k: v for k, v in runs[mode].items() if k in keys}

        report[name] = summarize(batch, subset("evidence"), subset("model"), reference, partial)
    if conversations:
        batch = conversation_suite()
        original = {tuple(c["turns"]) for c in history + fresh}
        if original.intersection(tuple(c["turns"]) for c in batch):
            raise ValueError("Repeated conversation in holdout")
        report["conversations"] = compare(batch, conversations, partial)
    report["eligible"] = all(r["eligible"] for r in report.values())
    report["context_replay"] = replay is not None
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--prepare", type=Path, help="Write questions and independent keys to a local directory"
    )
    parser.add_argument("--logs", type=Path, nargs="+")
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--replay",
        type=Path,
        help="Replace all multi-turn candidate outcomes after a context-only change",
    )
    parser.add_argument(
        "--conversations", type=Path, help="Paired logs for the separate conversation holdout"
    )
    parser.add_argument("--partial", action="store_true")
    args = parser.parse_args()
    if args.prepare:
        history, fresh, _ = suite()
        args.prepare.mkdir(exist_ok=True, parents=True)
        for name, data in [
            ("history", history),
            ("fresh", fresh),
            ("all", history + fresh),
            ("conversation", conversation_suite()),
        ]:
            (args.prepare / (name + ".json")).write_text(
                json.dumps(data, ensure_ascii=False, indent=1) + "\n"
            )
    if not args.logs:
        if args.prepare:
            return
        parser.error("Supply --prepare or --logs")
    report = evaluate(args.logs, args.partial, replay=args.replay, conversations=args.conversations)
    for name in ("regression", "fresh", "conversations"):
        if name not in report:
            continue
        result = report[name]
        print(name, len(result["outcomes"]), json.dumps(result["totals"]), result["response_ms"])
        print({k: {m: len(v) for m, v in d.items()} for k, d in result["versus"].items()})
    if args.output:
        args.output.write_text(json.dumps(report, indent=2) + "\n")
    if not args.partial and not report["eligible"]:
        raise SystemExit("Release gate failed. Keep the frozen default.")


if __name__ == "__main__":
    main()
