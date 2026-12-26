"""Prepare, queue or score the phase 3.2 comparison. The run itself does not score chat logs."""

import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DOCS = ROOT / "docs"
v31 = runpy.run_path(str(HERE / "benchmark-parcel-phase31.py"))
prior, bench = v31["prior"], v31["bench"]
save, questions, digest, normalize = (v31[k] for k in ("save", "questions", "digest", "normalize"))
BASELINES = ("model", "evidence", "phase31")
ARMS = (*BASELINES, "phase32")
# Rotate the first arm per scenario, as in the previous evaluation.
LIVE = ("phase32", *BASELINES)
JOBS = [("unseen", LIVE), ("repeat", LIVE), ("control", ("model",)), ("regression", ("phase32",))] + [
    ("browser-" + m, (m,)) for m in LIVE
]
SOURCES = [
    "scripts/benchmark-parcel-phase32.py",
    "scripts/parcel-phase32-cases.py",
    "scripts/parcel-phase32-reserved.py",
    "scripts/check-parcel-phase31-keys.py",
    "scripts/benchmark-parcel-phase31.py",
    "scripts/benchmark-parcel-conditions.py",
    "scripts/benchmark-parcel-planner.py",
    "scripts/check-semantics.py",
    "scripts/parcel-eval-reference.py",
    "scripts/parcel-planner-cases.py",
    "scripts/parcel-phase-cases.py",
    "scripts/parcel-condition-cases.py",
    "scripts/parcel-phase31-cases.py",
    "docs/parcel-phase31-results.json",
    "docs/parcel-phase32.sha256",
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def versions():
    hashes = prior["versions"]()
    for group in ("phase31", "phase32"):
        for line in (DOCS / f"parcel-{group}.sha256").read_text().splitlines():
            value, path = line.split("  ")
            if sha(ROOT / path) != value:
                raise ValueError("Changed implementation: " + path)
            hashes[path] = value
    old = json.loads((DOCS / "parcel-phase31-results.json").read_text())["freeze"]["versions"]
    source = (
        (ROOT / "server/parcel-phase31.mjs")
        .read_bytes()
        .split(b"\n// Shared with the opt-in phase 3.2 planner.")[0]
    )
    if hashlib.sha256(source).hexdigest() != old["server/parcel-phase31.mjs"]:
        raise ValueError("Changed original phase 3.1 code")
    for name in SOURCES:
        hashes[name] = sha(ROOT / name)
    return hashes


def suites():
    first, last, _, previous = v31["suites"]()
    archive = json.loads((DOCS / "parcel-phase31-results.json").read_text())
    if any(previous[k] != archive["freeze"][k] for k in ("regression", "unseen")):
        raise ValueError("Prior reference answers changed")
    history = first + last
    repeat = bench["generated"]("parcel-phase32-cases.py")
    fresh = bench["generated"]("parcel-phase32-reserved.py")
    if len(history) != 446 or len(repeat) != 96 or len(fresh) != 48:
        raise ValueError("Missing test material")
    seen = {normalize(t) for c in history for t in [*c["turns"], " ".join(c["turns"])]}
    for batch in (repeat, fresh):
        for case in batch:
            turns = case["turns"]
            if len(turns) != len(case.get("checks", [case])):
                raise ValueError("Missing answers")
            normalized = {normalize(q) for q in turns}
            if len(normalized) != len(turns) or normalized & seen or normalize(" ".join(turns)) in seen:
                raise ValueError("Repeated material " + case["id"])
            seen.update(normalized)
            seen.add(normalize(" ".join(turns)))
    if len({c["id"] for c in history + repeat + fresh}) != 590:
        raise ValueError("Duplicate identifiers")
    return history, fresh, repeat, archive


def prepare(folder):
    folder.mkdir(exist_ok=True, parents=True)
    if any(folder.iterdir()):
        raise ValueError("Choose an empty directory for a new run")
    hashes = versions()
    history, fresh, repeat, _ = suites()
    files = {
        "unseen": questions(fresh),
        "repeat": questions(repeat),
        "repeat-keys": repeat,
        "regression": questions(history),
        "control": questions(c for c in history if c.get("control") == "guide"),
        "unseen-keys": fresh,
        "regression-keys": history,
    }
    for name, payload in files.items():
        save(folder / (name + ".json"), payload)
    save(
        folder / "frozen.json",
        dict(versions=hashes, inputs={name: digest(v) for name, v in files.items()}),
    )
    print("Prepared", len(fresh), "fresh,", len(repeat), "repeated and", len(history), "previous cases")


def verify(folder):
    frozen = json.loads((folder / "frozen.json").read_text())
    if frozen["versions"] != versions():
        raise ValueError("Source changed after freeze")
    for name, value in frozen["inputs"].items():
        if digest(json.loads((folder / (name + ".json")).read_text())) != value:
            raise ValueError("Inputs changed: " + name)
    return frozen


def stamp(folder, job, state):
    data = dict(job=job, status=state, time=datetime.now().astimezone().isoformat(timespec="seconds"))
    print(json.dumps(data), flush=True)
    save(folder / "status.tmp", data)
    (folder / "status.tmp").replace(folder / "status.json")


def counts(folder, job, modes):
    path = folder / (job + ".log")
    if job.startswith("browser-"):
        if not path.exists():
            return 0, 24
        try:
            return prior["browser"](path)["checked"], 24
        except ValueError:
            return min(23, path.read_text().count("Model ms")), 24
    cases = json.loads((folder / (job + ".json")).read_text())
    expected = {c["id"]: len(c["turns"]) for c in cases}
    records = prior["read_logs"](path) if path.exists() else {}
    total = 0
    for (arm, iteration), rows in records.items():
        if arm not in modes or iteration != 1:
            raise ValueError("Unexpected experiment arm")
        for key, answers in rows.items():
            if len(answers) != expected[key]:
                raise ValueError("Incomplete conversation " + key)
            total += len(answers)
    return total, len(modes) * sum(expected.values())


def status(folder, jobs=JOBS):
    if (folder / "status.json").exists():
        print((folder / "status.json").read_text().strip())
    for job, modes in jobs:
        print(job, "%d/%d" % counts(folder, job, modes))


def run(folder, jobs=JOBS, validate=verify):
    validate(folder)
    # Use a single local inference service and one disposable database at a time.
    # The stock launcher verifies shard hashes. Do not inherit a model override,
    # a case filter, or a different replay date from the caller.
    env = {
        k: v for k, v in os.environ.items() if not k.startswith(("LOGISTICS_", "SEMANTIC_", "PARCEL_"))
    }
    env.update(LOGISTICS_GUIDE_BACKEND="mlx", PARCEL_REPLAY="2026-12-19")
    for job, modes in jobs:
        validate(folder)
        path = folder / (job + ".log")
        if path.exists():
            done, needed = counts(folder, job, modes)
            if done == needed:
                continue
            raise ValueError(
                f"Incomplete log preserved at {path}. Archive it before retrying that stage."
            )
        stamp(folder, job, "running")
        browser = job.startswith("browser-")
        launch = dict(env)
        if browser:
            if modes[0] == "phase30":
                launch["LOGISTICS_PARCEL_EVIDENCE"] = "1"
            elif modes[0] != "model":
                launch["LOGISTICS_PARCEL_" + modes[0].upper()] = "1"
        else:
            launch.update(
                SEMANTIC_REQUIRE_ACTIVITY="1" if job in ("unseen", "repeat") else "0",
                SEMANTIC_CASES=str(folder / (job + ".json")),
                SEMANTIC_MODES=",".join(modes),
            )
        try:
            with path.open("x") as stream:
                result = subprocess.run(
                    ["npm", "run", "test:parcels" if browser else "eval:parcels"],
                    cwd=ROOT,
                    env=launch,
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                )
            done, needed = counts(folder, job, modes)
            if done != needed:
                raise RuntimeError(f"{job} returned only {done} of {needed} turns")
            if result.returncode:
                # The browser suite emits all results before failing its quality assertion.
                if not browser or result.returncode != 1 or not prior["browser"](path)["failed"]:
                    raise RuntimeError("Test process failed, see " + str(path))
            validate(folder)
            stamp(folder, job, "complete")
        except BaseException:
            stamp(folder, job, "interrupted")
            raise
    stamp(folder, "all", "complete")


def audit(case, replies, stats):
    depth = 0
    for question, r in zip(case["turns"], replies, strict=True):
        if r.get("retained"):
            if not depth or r.get("checked") or r.get("execution") or r.get("analytics"):
                raise ValueError("Invalid retry")
            stats["preserved"] += 1
            continue
        submitted = r.get("execution")
        if not submitted:
            if r.get("analytics") or r.get("decision") == "model":
                raise ValueError("Untraced calculation")
            depth = 0
            continue
        steps = r["proposals"]
        if (
            not r["prepared"]
            or submitted != r["validation"]
            or not r["analytics"]
            or steps[-1] != {"missing": "none", "verdict": "correct"}
            or (r.get("checked") and r.get("decision") != "model")
        ):
            raise ValueError("Missing validation or approval")
        selection = submitted["selection"]
        edit = selection["measure"] == "refine"
        if edit:
            if (
                not 0 < depth < 5
                or submitted["depth"] != depth
                or not any(x.get("relation") in ("edit", "supply") for x in steps)
            ):
                raise ValueError("Edit detached from history")
            if steps[0].get("action") == "write" and {"effect": "report"} not in steps:
                raise ValueError("Unresolved operational action")
            stats["amendments"] += 1
        elif submitted["depth"] or (
            depth
            and {"relation": "standalone"} not in steps
            and {"dependency": "self contained"} not in steps
        ):
            raise ValueError("Unverified reset")
        depth = submitted["depth"] + 1
        first = next(i for i, s in enumerate(steps) if "measure" in s)
        if not any(x.get("coverage") == "available" for x in steps[:first]):
            raise ValueError("No coverage")
        links = [
            (k, v)
            for x in steps[first + 1 :]
            for k, v in x.items()
            if k.startswith("c") and k[1:].isdigit()
        ]
        windows = (len(question.split()) + 7) // 8
        if links != [(f"c{i}", "covered") for i in range(windows)]:
            raise ValueError("Missing coverage")
        literals = {
            k
            for k, v in selection.get("bindings", {}).items()
            if v not in ("city", "warehouse", "carrier", "customer", "shipper")
        }
        quantities = {k for k in literals if selection["bindings"][k] != "lookback"}
        if quantities and not any(
            set(x) == quantities
            and set(x.values())
            <= {
                "equal",
                "above",
                "at_least",
                "below",
                "at_most",
                "unchanged",
                "specified dates",
                "start date onward",
            }
            for x in steps[first + 1 : -2]
        ):
            raise ValueError("Missing independent quantitative check")
        required = {k for k, v in v31["DEFAULTS"].items() if selection.get(k, v) != v} | literals
        if not edit:
            required.add("measure")
        cursor = len(steps) - 2
        while required:
            proof = steps[cursor]
            if (
                cursor <= first
                or not proof
                or not set(proof) <= required
                or any(not q or q == "NO_SUPPORT" or q not in question for q in proof.values())
            ):
                raise ValueError("Unsubstantiated selection")
            required.difference_update(proof)
            cursor -= 1
        stats["aligned spans"] += len(links)
        stats["boundary decisions"] += sum("boundary" in x for x in steps)
        stats["verified" if r.get("checked") else "pending"] += 1


def dist(rows, arms=ARMS):
    rows = list(rows)
    return {arm: Counter(row[arm] for row in rows) for arm in arms}


def summarize(rows, baselines=BASELINES, candidate="phase32"):
    paired = {}
    for arm in baselines:
        paired[arm] = dict(
            gains=[k for k, v in rows.items() if v[arm] != "passed" and v[candidate] == "passed"],
            losses=[k for k, v in rows.items() if v[arm] == "passed" and v[candidate] != "passed"],
        )
    return dict(totals=dist(rows.values(), (*baselines, candidate)), paired=paired, outcomes=rows)


def compare(fresh, path, baselines=BASELINES, candidate="phase32", validate=audit):
    arms = (*baselines, candidate)
    # Preserve the existing scorer and its strict per-turn metric definitions.
    runs = prior["read_logs"](path)
    outcomes, details, groups, turns = {}, {}, {}, {}
    stats = Counter()
    for c in fresh:
        k = c["id"]
        entries = {a: runs[a, 1][k] for a in arms}
        validate(c, entries[candidate], stats)
        outcomes[k] = {a: bench["classify"](c, entries[a], []) for a in arms}
        for g in (k.split("-")[1], "conversation" if len(c["turns"]) > 1 else "single"):
            groups.setdefault(g, []).append(outcomes[k])
        details[k] = []
        for i, (text, check) in enumerate(zip(c["turns"], c.get("checks", [c]), strict=True)):
            category = (
                "control"
                if c.get("control")
                else "numerical"
                if check["expected"] is not None
                else "missing"
                if check.get("missing")
                else "unsupported"
            )
            step = {}
            view = {"question": text, "reference": check}
            for arm, replies in entries.items():
                one = replies[i]
                step[arm] = (
                    outcomes[k][arm]
                    if c.get("control")
                    else bench["classify"](
                        {**check, "id": k, "checks": [check], "turns": [text]}, [one], []
                    )
                )
                view[arm] = dict(
                    outcome=step[arm], answer=one["answer"], checked=one.get("checked"), ms=one["ms"]
                )
            details[k].append(view)
            turns.setdefault(category, []).append(step)
    return dict(
        **summarize(outcomes, baselines, candidate),
        audit=stats,
        turns=details,
        groups={g: dist(v, arms) for g, v in groups.items()},
        turn_totals={g: dist(v, arms) for g, v in turns.items()},
        elapsed_ms={a: v31["times"]([r for rows in runs[a, 1].values() for r in rows]) for a in arms},
    )


def score(folder, output):
    frozen = verify(folder)
    history, fresh, repeat, archive = suites()
    if frozen["inputs"]["repeat-keys"] != digest(repeat):
        raise ValueError("Prior holdout changed")
    if frozen["inputs"]["unseen-keys"] != digest(fresh) or frozen["inputs"]["regression-keys"] != digest(
        history
    ):
        raise ValueError("The reference answers changed")
    for job, modes in JOBS:
        done, n = counts(folder, job, modes)
        if done != n:
            raise ValueError("Incomplete run " + job)
    recorded = archive["regression"]["outcomes"] | archive["unseen"]["outcomes"]
    replay = prior["one_arm"](folder / "regression.log", "phase32", {c["id"] for c in history})
    controls = prior["one_arm"](
        folder / "control.log", "model", {c["id"] for c in history if c.get("control") == "guide"}
    )
    outcomes = {}
    stats = Counter()
    for c in history:
        k = c["id"]
        audit(c, replay[k], stats)
        outcomes[k] = {**recorded[k], "phase32": bench["classify"](c, replay[k], controls.get(k, []))}
    regression = dict(
        **summarize(outcomes), audit=stats, professor=dist(outcomes[f"A{i}"] for i in range(1, 6))
    )
    live = compare(fresh, folder / "unseen.log")
    repeated = compare(repeat, folder / "repeat.log")
    browser = {arm: prior["browser"](folder / f"browser-{arm}.log") for arm in ARMS}
    eligible = not browser["phase32"]["failed"] and all(
        not any(v["losses"] for v in batch["paired"].values())
        and not (set(batch["totals"]["phase32"]) - {"passed", "withheld"})
        for batch in (regression, repeated, live)
    )
    save(
        output,
        dict(
            freeze=frozen,
            unseen=live,
            repeat=repeated,
            regression=regression,
            browser=browser,
            eligible=eligible,
        ),
    )
    print("Fresh", live["totals"], "Replay", regression["totals"])
    if not eligible:
        raise SystemExit("Quality gate failed. Keep the frozen default.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "run", "status", "score"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    folder = args.folder.resolve()
    if args.command == "score":
        score(folder, args.output or folder / "results.json")
    else:
        {"prepare": prepare, "run": run, "status": status}[args.command](folder)


if __name__ == "__main__":
    main()
