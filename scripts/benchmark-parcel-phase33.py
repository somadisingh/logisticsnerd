"""Phase 3.3. Compare three stock planners live, then replay against the archived baselines."""

import argparse
from collections import Counter
import json
from pathlib import Path
import runpy
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
v32 = runpy.run_path(str(HERE / "benchmark-parcel-phase32.py"))
prior, bench, save, questions, digest, normalize, sha = (
    v32[k] for k in ("prior", "bench", "save", "questions", "digest", "normalize", "sha")
)
CANDIDATE = "phase33"
BASELINES = ("phase30", "phase31")
ARMS = (*BASELINES, CANDIDATE)
LIVE = (CANDIDATE, *BASELINES)
JOBS = [("unseen", LIVE), ("control", ("model",)), ("regression", (CANDIDATE,))] + [
    ("browser-" + m, (m,)) for m in LIVE
]
ARCHIVE = ROOT / "docs/parcel-phase32-results.json"


def versions():
    hashes = v32["versions"]()
    for line in (ROOT / "docs/parcel-phase33.sha256").read_text().splitlines():
        value, path = line.split("  ")
        if sha(ROOT / path) != value:
            raise ValueError("Changed phase 3.3 source: " + path)
        hashes[path] = value
    for path in (
        "docs/parcel-phase33.sha256",
        "docs/parcel-phase32-results.json",
        "scripts/parcel-phase33-cases.py",
        "scripts/benchmark-parcel-phase33.py",
    ):
        hashes[path] = sha(ROOT / path)
    return hashes


def suites():
    regression, reserved, repeat, _ = v32["suites"]()
    archive = json.loads(ARCHIVE.read_text())
    batches = {"regression": regression, "repeat": repeat, "unseen": reserved}
    history, recorded = [], {}
    for name, cases in batches.items():
        if digest(cases) != archive["freeze"]["inputs"][name + "-keys"]:
            raise ValueError("Historical keys changed for " + name)
        history.extend(cases)
        for k, row in archive[name]["outcomes"].items():
            recorded[k] = dict(phase30=row["evidence"], phase31=row["phase31"])
    if len(history) != 590 or set(recorded) != {c["id"] for c in history}:
        raise ValueError("Incomplete archive")
    fresh = bench["generated"]("parcel-phase33-cases.py")
    seen = {normalize(t) for c in history for t in [*c["turns"], " ".join(c["turns"])]}
    ids = set(recorded)
    for c in fresh:
        turns = c["turns"]
        keys = {normalize(q) for q in turns}
        if (
            keys & seen
            or len(keys) != len(turns)
            or normalize(" ".join(turns)) in seen
            or c["id"] in ids
            or len(turns) != len(c.get("checks", [c]))
        ):
            raise ValueError("Repeated or incomplete scenario " + c["id"])
        ids.add(c["id"])
        seen.update(keys)
        seen.add(normalize(" ".join(turns)))
    if len(fresh) != 80 or sum(len(c["turns"]) > 1 for c in fresh) != 40:
        raise ValueError("Expected 40 single cases and 40 conversations")
    return history, fresh, recorded


def prepare(folder):
    folder.mkdir(exist_ok=True, parents=True)
    if any(folder.iterdir()):
        raise ValueError("Choose an empty folder")
    hashes = versions()
    history, fresh, _ = suites()
    files = {
        "unseen": questions(fresh),
        "unseen-keys": fresh,
        "regression": questions(history),
        "regression-keys": history,
        "control": questions(c for c in history if c.get("control") == "guide"),
    }
    for key, values in files.items():
        save(folder / (key + ".json"), values)
    numeric = sum(step["expected"] is not None for c in fresh for step in c.get("checks", []))
    save(
        folder / "frozen.json",
        dict(versions=hashes, inputs={k: digest(v) for k, v in files.items()}, numeric=numeric),
    )
    print(
        f"Prepared {len(fresh)} fresh scenarios with {numeric} numerical expectations and {len(history)} prior cases"
    )


def verify(folder):
    frozen = json.loads((folder / "frozen.json").read_text())
    if frozen["versions"] != versions():
        raise ValueError("Implementation changed after freeze")
    for key, value in frozen["inputs"].items():
        if digest(json.loads((folder / (key + ".json")).read_text())) != value:
            raise ValueError("Inputs changed: " + key)
    return frozen


def audit(case, replies, stats):
    """Require the actual submitted query to have a validated, grounded, approved plan."""
    depth = 0
    for text, r in zip(case["turns"], replies, strict=True):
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
        steps = r["proposals"]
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
        if action == "write":
            if not edit or steps[1:3] != [{"intent": "report edit"}, {"relation": "amendment"}]:
                raise ValueError("Unresolved write")
            stats["disputed edits"] += 1
        if edit:
            if not 0 < depth < 5 or sent["depth"] != depth:
                raise ValueError("Detached edit")
            if action != "write" and not (
                {"scope": "amend"} in steps
                or (action != "report" and {"reference": "dependent"} in steps)
            ):
                raise ValueError("Missing amendment intent")
            stats["amendments"] += 1
        elif sent["depth"] or (
            depth
            and not (
                {"scope": "reset"} in steps
                or (action == "report" and {"reference": "standalone"} in steps)
            )
        ):
            raise ValueError("Missing reset")
        depth = sent["depth"] + 1
        first = next(i for i, v in enumerate(steps) if "measure" in v)
        if not any(s.get("coverage") == "available" for s in steps[:first]) or not any(
            s.get("inspect") and s["inspect"] in text for s in steps[:first]
        ):
            raise ValueError("Missing inventory")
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
        required = {k for k, v in v32["v31"]["DEFAULTS"].items() if selection.get(k, v) != v}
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


def score(folder, output):
    frozen = verify(folder)
    for job, modes in JOBS:
        done, needed = v32["counts"](folder, job, modes)
        if done != needed:
            raise ValueError("Incomplete " + job)
    history, fresh, recorded = suites()
    for name, cases in (("regression", history), ("unseen", fresh)):
        if digest(cases) != frozen["inputs"][name + "-keys"]:
            raise ValueError("Keys changed")
    live = v32["compare"](fresh, folder / "unseen.log", BASELINES, CANDIDATE, audit)
    replay = prior["one_arm"](folder / "regression.log", CANDIDATE, set(recorded))
    controls = prior["one_arm"](
        folder / "control.log", "model", {c["id"] for c in history if c.get("control") == "guide"}
    )
    rows = {}
    stats = Counter()
    for c in history:
        key = c["id"]
        audit(c, replay[key], stats)
        rows[key] = {
            **recorded[key],
            CANDIDATE: bench["classify"](c, replay[key], controls.get(key, [])),
        }
    regression = dict(
        **v32["summarize"](rows, BASELINES, CANDIDATE),
        audit=stats,
        professor=v32["dist"]([rows[f"A{i}"] for i in range(1, 6)], ARMS),
    )
    browser = {a: prior["browser"](folder / f"browser-{a}.log") for a in ARMS}
    eligible = (
        not browser[CANDIDATE]["failed"]
        and all(live["totals"][CANDIDATE]["passed"] > live["totals"][a]["passed"] for a in BASELINES)
        and all(
            not any(p["losses"] for p in b["paired"].values())
            and set(b["totals"][CANDIDATE]) <= {"passed", "withheld"}
            for b in (live, regression)
        )
    )
    save(
        output,
        dict(freeze=frozen, unseen=live, regression=regression, browser=browser, eligible=eligible),
    )
    print(
        "Fresh",
        live["totals"],
        "Replay",
        regression["totals"],
        "Browser",
        {a: r["passed"] for a, r in browser.items()},
    )
    if not eligible:
        raise SystemExit("Quality gate failed. Do not promote.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "run", "status", "score"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    folder = args.folder.resolve()
    if args.command == "prepare":
        prepare(folder)
    elif args.command == "status":
        v32["status"](folder, JOBS)
    elif args.command == "run":
        frozen = verify(folder)
        subprocess.run(
            [
                sys.executable,
                str(HERE / "check-parcel-phase31-keys.py"),
                str(folder),
                "--expected-total",
                str(frozen["numeric"]),
            ],
            check=True,
        )
        v32["run"](folder, JOBS, verify)
    else:
        score(folder, args.output or folder / "results.json")


if __name__ == "__main__":
    main()
