"""Score a frozen regression replay and a live paired holdout without sending answer keys to chat."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy
import unicodedata

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent / "docs"
bench = runpy.run_path(str(HERE / "benchmark-parcel-planner.py"))
read_logs = bench["CHECK"]["load"]


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def versions():
    hashes = {}
    for name in ("base", "candidate"):
        for line in (DOCS / f"parcel-{name}.sha256").read_text().splitlines():
            expected, path = line.split("  ")
            if hashlib.sha256((HERE.parent / path).read_bytes()).hexdigest() != expected:
                raise ValueError(f"Frozen file changed: {path}")
            hashes[path] = expected
    return hashes


def normalized(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def batches():
    history, fresh, _ = bench["suite"]()
    groups = dict(regression=history, fresh=fresh, conversations=bench["conversation_suite"]())
    seen = {normalized(" ".join(c["turns"])) for group in groups.values() for c in group}
    unseen = bench["generated"]("parcel-condition-cases.py")
    keys = {normalized(" ".join(c["turns"])) for c in unseen}
    if len(keys) != 80 or len(unseen) != 80 or len(seen) != 302 or keys & seen:
        raise ValueError("Repeated or missing holdout")
    if sum(len(c["turns"]) for c in unseen) != 120 or any(
        len(c["turns"]) != len(c["checks"]) for c in unseen
    ):
        raise ValueError("Missing turn or reference answer")
    return groups, unseen


def questions(cases):
    return [{k: v for k, v in c.items() if k in ("id", "turns", "control")} for c in cases]


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def prepare(folder, groups, unseen):
    folder.mkdir(exist_ok=True, parents=True)
    previous = [c for batch in groups.values() for c in batch]
    save(folder / "regression.json", questions(previous))
    save(folder / "control.json", questions(c for c in previous if c.get("control") == "guide"))
    save(folder / "unseen.json", questions(unseen))
    save(folder / "unseen-keys.json", unseen)
    save(
        folder / "frozen.json",
        dict(versions=versions(), regression=digest(groups), unseen=digest(unseen)),
    )


def one_arm(path, mode, keys):
    runs = read_logs(path)
    if set(runs) != {(mode, 1)} or set(runs[mode, 1]) != keys:
        raise ValueError(f"Expected exactly one {mode} reply per scenario in {path}")
    return runs[mode, 1]


def browser(path):
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.startswith('{"checked"')]
    if len(rows) != 1 or rows[0]["checked"] != 24 or len(rows[0]["failed"]) + rows[0]["passed"] != 24:
        raise ValueError("Incomplete browser comparisons")
    return rows[0]


def strict(report):
    diagnostics = report["diagnostics"]
    if diagnostics["inventoried turns"] != diagnostics["verified turns"] + diagnostics["pending turns"]:
        raise ValueError("Missing pre-plan checks")


def score(folder, groups, unseen):
    run = json.loads((folder / "frozen.json").read_text())
    if run != dict(versions=versions(), regression=digest(groups), unseen=digest(unseen)):
        raise ValueError("Benchmark changed after freeze")
    previous = [c for batch in groups.values() for c in batch]
    for file, cases in (("regression", previous), ("unseen", unseen)):
        if questions(cases) != json.loads((folder / (file + ".json")).read_text()):
            raise ValueError("Unexpected question set")
    current = one_arm(folder / "regression.log", "evidence", {c["id"] for c in previous})
    controls = one_arm(
        folder / "control.log", "model", {c["id"] for c in previous if c.get("control") == "guide"}
    )
    archive = json.loads((DOCS / "parcel-phase-results.json").read_text())
    if archive["versions"]["frozen_planner"] != run["versions"]["server/parcel-planner.mjs"]:
        raise ValueError("Archived planner does not match")
    result = {}
    for name, batch in groups.items():
        old = archive[name]["outcomes"]
        rows = {c["id"]: current[c["id"]] for c in batch}
        if set(rows) != set(old):
            raise ValueError("Unexpected archive IDs")
        references = {key: (v["model"], v["evidence"]) for key, v in old.items()}
        result[name] = bench["summarize"](
            batch, rows, controls, references, reference_labels=("model", "previous")
        )
        strict(result[name])
    result["unseen"] = bench["compare"](unseen, folder / "unseen.log")
    strict(result["unseen"])
    paired = read_logs(folder / "unseen.log")
    # Export only the synthetic test messages and visible answers. Keep the
    # checks for every turn, including a successful first turn followed by a failure.
    arms = ("model", "evidence")
    details = {}
    per_turn = {arm: Counter() for arm in arms}
    for c in unseen:
        key = c["id"]
        details[key] = []
        for i, (text, step) in enumerate(zip(c["turns"], c["checks"], strict=True)):
            view = {"question": text, "key": step}
            for arm in arms:
                reply = paired[arm, 1][key][i]
                passed = bench["classify"](
                    {**step, "id": key, "checks": [step], "turns": [text]}, [reply], []
                )
                view[arm] = dict(
                    outcome=passed, answer=reply["answer"], checked=reply.get("checked"), ms=reply["ms"]
                )
                if len(c["turns"]) > 1:
                    per_turn[arm][passed] += 1
            details[key].append(view)
    result["unseen"]["conversation_turn_outcomes"] = per_turn
    result["unseen"]["turns"] = details
    eligible = all(r["eligible"] for r in result.values())
    result["browser"] = {arm: browser(folder / f"browser-{arm}.log") for arm in ("model", "evidence")}
    result.update(eligible=eligible and not result["browser"]["evidence"]["failed"], freeze=run)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    batch, unseen = batches()
    if args.prepare:
        prepare(args.folder, batch, unseen)
        return
    result = score(args.folder, batch, unseen)
    if args.output:
        save(args.output, result)
    for name in [*batch, "unseen"]:
        print(name, json.dumps(result[name]["totals"]))
    if not result["eligible"]:
        raise SystemExit("Quality gate failed. Keep the frozen planner.")


if __name__ == "__main__":
    main()
