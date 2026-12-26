"""Reproduce the three stock-model arms, keeping answer keys out of chat."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy
import re
from statistics import median, quantiles

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent / "docs"
prior = runpy.run_path(str(HERE / "benchmark-parcel-conditions.py"))
bench = prior["bench"]
normalize = prior["normalized"]
save, questions, digest = (prior[k] for k in ("save", "questions", "digest"))
ARMS = ("model", "evidence", "phase31")
DEFAULTS = dict(calendar="default", group_by="none", rank="none", status="all")


def freeze(history, fresh):
    hashes = prior["versions"]()
    for row in (DOCS / "parcel-phase31.sha256").read_text().splitlines():
        expected, name = row.split("  ")
        if hashlib.sha256((HERE.parent / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Phase 3.1 source changed: {name}")
        hashes[name] = expected
    return dict(versions=hashes, regression=digest(history), unseen=digest(fresh))


def suites():
    previous, last = prior["batches"]()
    history = [case for batch in [*previous.values(), last] for case in batch]
    fresh = bench["generated"]("parcel-phase31-cases.py")
    archive = json.loads((DOCS / "parcel-condition-results.json").read_text())
    manifest = archive["freeze"]
    if digest(previous) != manifest["regression"] or digest(last) != manifest["unseen"]:
        raise ValueError("Recorded results are for different questions or reference answers")
    run = freeze(history, fresh)
    # Check archived code as well as the full current hashes checked by freeze().
    # The phase 3.3 extension is opt-in and changes no existing selection.
    for name, value in manifest["versions"].items():
        observed = run["versions"][name]
        if name == "server/parcel-evidence.mjs":
            prefix = (HERE.parent / name).read_bytes().split(b"\n// Phase 3.3 imports")[0]
            observed = hashlib.sha256(prefix).hexdigest()
        if name == "logistics_persistence/semantics/planner.py":
            prefix = re.sub(
                rb"    # Optional phase 3.3 extension\n.*?    # End extension\n",
                b"",
                (HERE.parent / name).read_bytes(),
                flags=re.DOTALL,
            )
            observed = hashlib.sha256(prefix).hexdigest()
        if (
            name not in ("server/local-guide.mjs", "scripts/evaluate-semantics.mjs")
            and observed != value
        ):
            raise ValueError("Prior planner or data changed")
    seen = {normalize(t) for c in history for t in [*c["turns"], " ".join(c["turns"])]}
    turns = [normalize(t) for c in fresh for t in c["turns"]]
    if (
        len(fresh) != 64
        or len(turns) != 92
        or len(set(turns)) != 92
        or seen.intersection(turns)
        or any(normalize(" ".join(c["turns"])) in seen for c in fresh)
        or len({c["id"] for c in history + fresh}) != 446
    ):
        raise ValueError("Missing or repeated test material")
    if any(len(c["turns"]) != len(c["checks"]) for c in fresh if not c.get("control")):
        raise ValueError("Reference answers must cover the entire conversation")
    return history, fresh, archive, run


def audit(case, replies, stats):
    """Check the model trace and actual validated/submitted payloads independently."""
    depth = 0
    for text, reply in zip(case["turns"], replies, strict=True):
        steps = reply["proposals"]
        submitted = reply.get("execution")
        if reply.get("retained"):
            if not depth or submitted or reply.get("checked"):
                raise ValueError("Invalid snapshot retention")
            stats["retained snapshots"] += 1
            continue
        if not submitted:
            if reply.get("analytics") or reply.get("decision") == "model":
                raise ValueError("Untraced query")
            depth = 0
            continue
        if (
            not reply["prepared"]
            or not reply["analytics"]
            or submitted != reply["validation"]
            or steps[-1] != {"missing": "none", "verdict": "correct"}
            or (reply.get("checked") and reply.get("decision") != "model")
        ):
            raise ValueError("Request executed without validation or approval")
        selection = submitted["selection"]
        amend = selection["measure"] == "refine"
        if amend:
            if not 0 < depth < 5 or submitted["depth"] != depth or steps[0]["action"] == "report":
                raise ValueError("Invalid amendment history")
            if steps[0]["action"] == "write":
                if steps[1:3] != [{"intent": "report edit"}, {"relation": "amendment"}]:
                    raise ValueError("Disputed action lacks model confirmation")
                stats["disputed edits"] += 1
            stats["amendments"] += 1
        elif submitted["depth"] or steps[0] != {"action": "report"}:
            raise ValueError("Previous state leaked into a standalone request")
        depth = submitted["depth"] + 1
        if not any(s.get("inspect") and s["inspect"] in text for s in steps if isinstance(s, dict)):
            raise ValueError("Missing inspection evidence")
        coverage = next(i for i, s in enumerate(steps) if s.get("coverage") == "available")
        first = next(i for i, s in enumerate(steps) if "measure" in s)
        if first <= coverage:
            raise ValueError("Missing independent inventory")
        if any(s.get("output") == "count" for s in steps[:first]) and not any(
            "event" in s for s in steps[:first]
        ):
            raise ValueError("Missing event reading")
        # Proof batches are contiguous just before approval. A pure entity
        # edit is already bound by the authorized literal inventory.
        required = {k for k, v in DEFAULTS.items() if selection.get(k, v) != v}
        if not amend:
            required.add("measure")
        required.update(
            k
            for k, v in selection.get("bindings", {}).items()
            if v not in ("warehouse", "city", "carrier", "customer", "shipper")
        )
        cursor = len(steps) - 2
        while required and cursor > first:
            proof = steps[cursor]
            if not set(proof) <= required or any(
                not quote or quote == "NO_SUPPORT" or quote not in text for quote in proof.values()
            ):
                raise ValueError(f"Invalid evidence for {case['id']}")
            required.difference_update(proof)
            cursor -= 1
        if required:
            raise ValueError(f"Uncited claims for {case['id']}: {required}")
        repairs = steps[first + 1 : cursor + 1]
        if len(repairs) > 3 or any(
            len(s) != 1 or not set(s) <= {"status", "rank", "measure"} for s in repairs
        ):
            raise ValueError("Unexpected repair")
        fields = set()
        for s in repairs:
            k, value = next(iter(s.items()))
            alternative = (
                steps[coverage].get(k)
                if k != "measure"
                else next(x["event"] for x in steps[:first] if "event" in x)
            )
            if k in fields or value != selection[k] or value not in (alternative, steps[first][k]):
                raise ValueError("Unbounded revision")
            fields.add(k)
        stats["reconciled turns"] += bool(repairs)
        stats["revised turns"] += any(steps[first][k] != selection[k] for k in fields)
        stats["verified" if reply.get("checked") else "pending"] += 1


def distribution(rows):
    return {arm: Counter(r[arm] for r in rows) for arm in ARMS}


def summary(rows):
    result = {"totals": distribution(list(rows.values())), "paired": {}, "outcomes": rows}
    for other in ARMS[:2]:
        result["paired"][other] = dict(
            gains=[k for k, v in rows.items() if v[other] != "passed" and v["phase31"] == "passed"],
            losses=[k for k, v in rows.items() if v[other] == "passed" and v["phase31"] != "passed"],
        )
    return result


def times(replies):
    values = [r["ms"] for r in replies]
    return dict(
        n=len(values), median=median(values), p95=round(quantiles(values, n=20, method="inclusive")[18])
    )


def fresh_results(cases, path):
    runs = prior["read_logs"](path)
    if set(runs) != {(arm, 1) for arm in ARMS} or any(
        set(rows) != {c["id"] for c in cases} for rows in runs.values()
    ):
        raise ValueError("The holdout needs exactly one complete run for each version")
    stats = Counter()
    outcomes, details = {}, {}
    groups = {}
    turns = {}
    timings = {arm: [] for arm in ARMS}
    for c in cases:
        key = c["id"]
        group = key.split("-")[1]
        outcomes[key] = {}
        details[key] = []
        replies = {arm: runs[arm, 1][key] for arm in ARMS}
        audit(c, replies["phase31"], stats)
        for arm in ARMS:
            outcomes[key][arm] = bench["classify"](c, replies[arm], [])
            timings[arm].extend(replies[arm])
        for name in (group, "conversation" if len(c["turns"]) > 1 else "single"):
            groups.setdefault(name, []).append(outcomes[key])
        for i, (text, check) in enumerate(zip(c["turns"], c.get("checks", [c]), strict=True)):
            category = (
                "control"
                if c.get("control")
                else "numerical"
                if check["expected"] is not None
                else "missing input"
                if check.get("missing")
                else "unsupported"
            )
            view = {
                "question": text,
                "reference": {k: v for k, v in check.items() if k not in ("turns", "id")},
            }
            step = {}
            for arm in ARMS:
                reply = replies[arm][i]
                step[arm] = (
                    outcomes[key][arm]
                    if c.get("control")
                    else bench["classify"](
                        {**check, "id": key, "checks": [check], "turns": [text]}, [reply], []
                    )
                )
                view[arm] = dict(
                    outcome=step[arm],
                    answer=reply["answer"],
                    checked=reply.get("checked"),
                    ms=reply["ms"],
                )
            details[key].append(view)
            turns.setdefault(category, []).append(step)
            if len(c["turns"]) > 1:
                turns.setdefault("conversation", []).append(step)
    return dict(
        **summary(outcomes),
        groups={k: distribution(v) for k, v in groups.items()},
        turn_totals={k: distribution(v) for k, v in turns.items()},
        elapsed_ms={k: times(v) for k, v in timings.items()},
        audit=stats,
        turns=details,
    )


def regression_results(cases, folder, archive):
    rows = prior["one_arm"](folder / "regression.log", "phase31", {c["id"] for c in cases})
    controls = prior["one_arm"](
        folder / "control.log", "model", {c["id"] for c in cases if c.get("control") == "guide"}
    )
    slices = ("regression", "fresh", "conversations", "unseen")
    recorded = {k: v for group in slices for k, v in archive[group]["outcomes"].items()}
    stats = Counter()
    outcomes = {}
    for case in cases:
        k = case["id"]
        audit(case, rows[k], stats)
        outcomes[k] = {arm: recorded[k][arm] for arm in ARMS[:2]}
        outcomes[k]["phase31"] = bench["classify"](case, rows[k], controls.get(k, []))
    groups = {g: distribution([outcomes[k] for k in archive[g]["outcomes"]]) for g in slices}
    groups["professor"] = distribution([outcomes[f"A{i}"] for i in range(1, 6)])
    return dict(**summary(outcomes), groups=groups, audit=stats)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    history, fresh, archive, manifest = suites()
    folder = args.folder
    if args.prepare:
        folder.mkdir(exist_ok=True, parents=True)
        if any(folder.glob("*.log")):
            raise ValueError("Prepare in a new folder before inference")
        save(folder / "regression.json", questions(history))
        save(folder / "control.json", questions(c for c in history if c.get("control") == "guide"))
        save(folder / "unseen.json", questions(fresh))
        save(folder / "unseen-keys.json", fresh)
        save(folder / "frozen.json", manifest)
        return
    if (
        manifest != json.loads((folder / "frozen.json").read_text())
        or questions(history) != json.loads((folder / "regression.json").read_text())
        or questions(fresh) != json.loads((folder / "unseen.json").read_text())
    ):
        raise ValueError("Inputs or implementation changed after freeze")
    result = dict(
        freeze=manifest,
        unseen=fresh_results(fresh, folder / "unseen.log"),
        regression=regression_results(history, folder, archive),
        browser={**archive["browser"], "phase31": prior["browser"](folder / "browser-phase31.log")},
    )
    result["eligible"] = (
        all(
            not any(arm["losses"] for arm in result[group]["paired"].values())
            and not (set(result[group]["totals"]["phase31"]) - {"passed", "withheld"})
            for group in ("unseen", "regression")
        )
        and not result["browser"]["phase31"]["failed"]
    )
    if args.output:
        save(args.output, result)
    for k in ("unseen", "regression"):
        print(k, result[k]["totals"])
    if not result["eligible"]:
        raise SystemExit("Quality gate failed. Keep the frozen default.")


if __name__ == "__main__":
    main()
