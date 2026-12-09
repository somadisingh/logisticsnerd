"""Compare matched-state and paraphrase additions on the audited development cases."""

import argparse
import fcntl
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from random import SystemRandom
import re
import sys
from tempfile import mkdtemp
from time import perf_counter

import local_ai_augmentation as data


SPEC = spec_from_file_location("corrected_adapter", Path(__file__).with_name("ministral-corrected-adapter.py"))
corrected = module_from_spec(SPEC)
SPEC.loader.exec_module(corrected)
stock, trial, scoring = corrected.stock, corrected.trial, corrected.scoring
OUTPUT = data.BASE.with_name("ministral-augmentation")
TRACER = Path(__file__).with_name("local_ai_training_trace.py")
VARIANTS = ("stock", "corrected-100", *data.ARMS)
read_json, write_json = stock.read_json, stock.write_json


def runtime_spec(suite):
    spec = stock.run_spec(stock.verify_assets(), suite)
    frozen = read_json(corrected.prompts.BASELINE / "run-spec.json")
    if any(frozen.get(k) != v for k, v in spec.items()):
        raise ValueError("The pinned stock runtime changed")
    return spec


def preflight(suite, articles, inputs, spec):
    from mlx_lm.tuner.datasets import ChatDataset
    from mlx_lm.utils import load_config, load_tokenizer

    manifest = data.prepare(OUTPUT, suite, articles)
    options = {"trust_remote_code": False, "local_files_only": True}
    eos = load_config(corrected.MODEL).get("eos_token_id")
    tokenizer = load_tokenizer(corrected.MODEL, options, eos)
    original = load_tokenizer(Path(spec["checkpoint"]["tokenizerSource"]), {**options, "fix_mistral_regex": False}, eos)
    tokens, _, _ = stock.prepare_runtime(corrected.MODEL, {"stock": inputs}, tokenizer)
    checks = {}
    for arm in data.ARMS:
        path = OUTPUT / arm
        checks[arm] = trial.token_check(path, tokenizer, original)
        for split, stats in checks[arm].items():
            rows = trial.read_lines(path / "data" / f"{split}.jsonl")
            view = ChatDataset(rows, tokenizer, mask_prompt=True)
            sizes = [(len(tokens), len(tokens) - offset) for tokens, offset in map(view.process, rows)]
            if max(target for _, target in sizes) > trial.MAX_REPLY or max(total for total, _ in sizes) >= trial.MAX_SEQUENCE:
                raise ValueError(f"A {arm} {split} row exceeds the matched budgets")
            stats.update(promptTokens=sum(total - target for total, target in sizes),
                         targetTokens=sum(target for _, target in sizes), lossTokens=sum(target + 1 for _, target in sizes),
                         newTargetTokens=sum(target for _, target in sizes[-manifest["additionRows"]:]) if split == "train" else 0)
    for field in ("targetTokens", "newTargetTokens"):
        a, b = (checks[arm]["train"][field] for arm in data.ARMS)
        if abs(a - b) > max(a, b) * 0.02:
            raise ValueError(f"Supervised exposure differs by over 2% for {field}: {a} vs {b}")
    trial.write_once(OUTPUT / "experiment.json", {"spec": spec, "data": manifest, "preflight": checks,
        "developmentCases": len(inputs), "maxDevelopmentPromptTokens": max(map(len, tokens["stock"].values())),
        "sourcesSha256": {p.name: trial.bench.file_digest(p) for p in (Path(__file__), Path(data.__file__), TRACER)}})
    print(f"Verified both 128-row training sets, the same 24 validation rows and 44 development inputs. {checks}")


def verify_arm(path, arm, experiment, spec):
    if experiment["spec"] != spec or experiment["data"]["pairFileSha256"] != trial.bench.file_digest(data.PAIRS):
        raise ValueError("The model or pair deck changed after preflight")
    for p in (Path(__file__), Path(data.__file__), TRACER):
        if trial.bench.file_digest(p) != experiment["sourcesSha256"][p.name]:
            raise ValueError(f"The runner changed after preflight: {p}")
    for split, digest in (("train", experiment["data"]["trainSha256"][arm]),
                          ("valid", experiment["data"]["base"]["dataSha256"]["valid"])):
        if trial.bench.file_digest(path / "data" / f"{split}.jsonl") != digest:
            raise ValueError(f"The frozen {arm} {split} data changed")


def train(path, smoke, experiment, arm):
    stage = "smoke" if smoke else "training"
    marker = path / f"{stage}-complete.json"
    if marker.is_file():
        print(f"{arm} {stage} is complete.")
        return
    if not smoke and not (path / "smoke-complete.json").is_file():
        raise ValueError(f"Complete the {arm} smoke test first")
    old = read_json(data.BASE / "training-complete.json")
    recipe = read_json(Path(old["adapter"]).parent / "config.json")
    if recipe["learning_rate"] != 1e-5 or recipe["lora_parameters"]["rank"] != 8 or recipe["seed"] != trial.SEED:
        raise ValueError("The corrected-supervision training recipe differs")
    parent = path / stage
    parent.mkdir(exist_ok=True)
    attempt = Path(mkdtemp(prefix="attempt-", dir=parent))
    ids = path / "training-ids.jsonl"
    if smoke:
        train_rows = trial.read_lines(path / "data/train.jsonl")
        smoke_rows = trial.read_lines(path / "smoke-data/train.jsonl")
        full_ids = trial.read_lines(ids)
        ids = attempt / "training-ids.jsonl"
        trial.write_lines(ids, [full_ids[train_rows.index(row)] for row in smoke_rows])
    iters = 2 if smoke else experiment["data"]["trainRows"]
    config = attempt / "config.json"
    adapter = attempt / "adapter"
    write_json(config, {**recipe, "model": str(corrected.MODEL), "data": str(path / ("smoke-data" if smoke else "data")),
        "iters": iters, "save_every": iters, "adapter_path": str(adapter), "steps_per_eval": 2 if smoke else 64,
        "val_batches": 1 if smoke else -1, "steps_per_report": 1 if smoke else 16})
    trace = attempt / "exposure.jsonl"
    started = perf_counter()
    trial.run_logged(["/usr/bin/time", "-l", sys.executable, "-B", str(TRACER), str(config), str(ids), str(trace)],
        attempt / "training.log", trial.settings(path, offline=True))
    ledger = trial.read_lines(trace)
    identity = trial.read_lines(ids)
    if (len(ledger) != iters or sorted(row["rowIndex"] for row in ledger) != list(range(iters))
            or any(row["iteration"] != i or row["id"] != identity[row["rowIndex"]]["id"] for i, row in enumerate(ledger, 1))):
        raise ValueError("The trace does not show exactly one pass on the expected rows")
    target = adapter / "adapters.safetensors"
    numbered = adapter / f"{iters:07d}_adapters.safetensors"
    digest = trial.bench.file_digest(target)
    if trial.bench.file_digest(numbered) != digest or not trial.adapter_layout(target):
        raise ValueError("The final numbered adapter differs from the evaluated file")
    totals = {key: sum(row[key] for row in ledger) for key in ("targetTokens", "lossTokens")}
    if not smoke and any(totals[field] != experiment["preflight"][arm]["train"][field] for field in totals):
        raise ValueError(f"Observed training exposure differs from the preflight counts: {totals}")
    trial.write_once(marker, {"adapter": str(adapter), "adapterSha256": digest, "iterations": iters,
        "adapterConfigSha256": trial.bench.file_digest(adapter / "adapter_config.json"),
        "trainingConfigSha256": trial.bench.file_digest(config), "exposureSha256": trial.bench.file_digest(trace),
        "optimizerUpdates": ledger[-1]["optimizerUpdate"], **totals, "elapsedSeconds": round(perf_counter() - started, 2)})


def trained_adapter(path):
    result = read_json(path / "training-complete.json")
    adapter = Path(result["adapter"])
    for name, key in (("adapters.safetensors", "adapterSha256"), ("adapter_config.json", "adapterConfigSha256")):
        if trial.bench.file_digest(adapter / name) != result[key]:
            raise ValueError(f"The evaluated adapter changed: {adapter / name}")
    return adapter, result


def loss(path, adapter, result):
    destination = path / "validation-loss.json"
    if destination.is_file():
        return
    validation = path / "validation-loss-data"
    trial.write_lines(validation / "test.jsonl", trial.read_lines(path / "data/valid.jsonl"))
    config = path / "validation-loss-config.json"
    trial.write_once(config, {"model": str(corrected.MODEL), "data": str(validation), "train": False, "test": True,
        "batch_size": 1, "max_seq_length": trial.MAX_SEQUENCE, "test_batches": -1, "mask_prompt": True,
        "seed": trial.SEED, "adapter_path": str(adapter), "trust_remote_code": False})
    log = path / "validation-loss.log"
    trial.run_logged([sys.executable, "-B", "-m", "mlx_lm", "lora", "--config", str(config)], log, trial.settings(path, offline=True))
    matches = re.findall(r"Test loss ([\d.]+), Test ppl ([\d.]+)\.", log.read_text(encoding="utf-8"))
    if not matches:
        raise ValueError(f"No saved-weight loss in {log}")
    value, perplexity = map(float, matches[-1])
    trial.write_once(destination, {"rows": 24, "loss": value, "perplexity": perplexity, "adapterSha256": result["adapterSha256"],
        "dataSha256": trial.bench.file_digest(validation / "test.jsonl")})


def evaluate(path, suite, inputs, spec, adapter, result):
    from mlx_lm.utils import load_config, load_tokenizer

    trial.write_once(path / "run-spec.json", {**spec, "adapter": str(adapter), "adapterSha256": result["adapterSha256"],
        "adapterConfigSha256": result["adapterConfigSha256"], "stockControlSha256": trial.bench.file_digest(corrected.prompts.BASELINE / "raw-replies.jsonl")})
    trial.write_lines(path / "inputs.jsonl", inputs)
    replies = stock.saved_replies(path, inputs)
    pending = [row for row in inputs if row["caseId"] not in replies]
    if pending:
        import mlx.core as mx
        from mlx_lm import load
        from mlx_lm.sample_utils import make_sampler

        options = {"trust_remote_code": False, "local_files_only": True}
        tokenizer = load_tokenizer(corrected.MODEL, options, load_config(corrected.MODEL).get("eos_token_id"))
        prefixes, vocabulary, grammars = stock.prepare_runtime(corrected.MODEL, {"adapter": inputs}, tokenizer)
        mx.random.seed(trial.SEED)
        started = perf_counter()
        model, tokenizer = load(str(corrected.MODEL), adapter_path=str(adapter), tokenizer_config=options)
        print(f"Loaded {path.name} in {perf_counter() - started:.2f} s. Resuming at {len(replies)}/{len(inputs)}.")
        sampler = make_sampler(temp=0.0)
        for i, row in enumerate(pending):
            case = row["caseId"]
            metrics = stock.generation(model, tokenizer, prefixes["adapter"][case], vocabulary, grammars[case], sampler)
            answer = {"caseId": case, "inputSha256": row["inputSha256"], "firstCaseAfterLoad": i == 0, **metrics}
            write_json(path / "answers" / f"{case}.json", answer)
            replies[case] = answer
            print(f"{path.name}: {len(replies)}/{len(inputs)} {case} ({metrics['elapsedMs'] / 1000:.1f} s)")
    ordered = [replies[row["caseId"]] for row in inputs]
    trial.write_lines(path / "raw-replies.jsonl", ({k: row[k] for k in corrected.prompts.RAW_FIELDS} for row in ordered))
    trial.write_once(path / "summary.json", stock.summarize(suite["cases"], ordered))


def worker(stage, arm):
    suite, articles, inputs, _ = corrected.frozen_inputs()
    spec = runtime_spec(suite)
    if stage == "check":
        preflight(suite, articles, inputs, spec)
        return
    path = OUTPUT / arm
    manifest = read_json(OUTPUT / "experiment.json")
    verify_arm(path, arm, manifest, spec)
    if stage in ("smoke", "train"):
        train(path, stage == "smoke", manifest, arm)
        return
    adapter, result = trained_adapter(path)
    if stage == "loss":
        loss(path, adapter, result)
    else:
        evaluate(path, suite, inputs, spec, adapter, result)


def review(stage):
    suite, articles, inputs, _ = corrected.frozen_inputs()
    folders = {"stock": corrected.prompts.BASELINE, "corrected-100": data.BASE / "iter-100",
               **{arm: OUTPUT / arm for arm in data.ARMS}}
    variants = {name: corrected.prompts.complete_replies(folder, inputs) for name, folder in folders.items()}
    schedules = []
    for arm in data.ARMS:
        adapter, result = trained_adapter(folders[arm])
        trace = adapter.parent / "exposure.jsonl"
        if trial.bench.file_digest(trace) != result["exposureSha256"]:
            raise ValueError(f"The trace changed for {arm}")
        schedules.append([step["rowIndex"] for step in trial.read_lines(trace)])
    if schedules[0] != schedules[1]:
        raise ValueError("The two arms consumed different row schedules")
    cases = suite["cases"]
    destination = OUTPUT / "review"
    key_path = destination / "blind-review-key.json"
    packet_path = destination / "blind-review.json"
    labels = tuple("ABCD")
    if stage == "blind":
        rng = SystemRandom()
        key = read_json(key_path) if key_path.is_file() else {c["id"]: dict(zip(labels, rng.sample(VARIANTS, 4), strict=True)) for c in cases}
        trial.write_once(key_path, key)
        trial.write_once(packet_path, [{**case, "guides": [articles[g] for g in case["suppliedGuideIds"]],
            "replies": {label: variants[key[case["id"]][label]][case["id"]]["raw"] for label in labels},
            "grades": dict.fromkeys(labels)} for case in cases])
        print(f"Blind packet written to {destination}")
        return

    packet = read_json(packet_path)
    grade_path = destination / "blind-grades.json"
    grades = read_json(grade_path)
    if set(grades) != {case["id"] for case in cases}:
        raise ValueError("Need a blind grade for each development case")
    for case, row in zip(cases, packet, strict=True):
        if any(row.get(k) != value for k, value in case.items()) or set(grades[case["id"]]) != set(labels):
            raise ValueError("The frozen review case or grade labels differ")
        for label, grade in grades[case["id"]].items():
            scoring.validate_grade(case, label, grade)
    key = read_json(key_path)
    scores = {name: [] for name in variants}
    for case, row in zip(cases, packet, strict=True):
        cid = case["id"]
        if set(key[cid]) != set(labels) or set(key[cid].values()) != set(variants):
            raise ValueError(f"Review key differs for {cid}")
        for label, name in key[cid].items():
            answer = variants[name][cid]
            if answer["raw"] != row["replies"][label]:
                raise ValueError(f"Reviewed reply differs for {cid}/{label}")
            score = scoring.score(case, label, grades[cid][label], answer)
            if score["grade"] == "complete" and score["exactApprovedCode"] is False:
                raise ValueError(f"Complete checklist contradicts the exact-code check for {cid}/{label}")
            scores[name].append(score)
    metrics = {name: scoring.summarize(scores[name], read_json(folder / "summary.json")) for name, folder in folders.items()}
    trial.write_once(destination / "scored.json", {"metrics": metrics, "cases": scores,
        "gradesSha256": trial.bench.file_digest(grade_path), "packetSha256": trial.bench.file_digest(packet_path)})
    for name, values in metrics.items():
        print(name, values["overall"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stages = ("check", "smoke", "train", "loss", "evaluate", "blind", "score")
    parser.add_argument("stage", choices=(*stages, *(f"_{name}" for name in stages[:5])))
    parser.add_argument("--arm", choices=data.ARMS)
    args = parser.parse_args()
    stage = args.stage.removeprefix("_")
    if (stage in stages[1:5]) != (args.arm is not None):
        parser.error("Specify one arm with smoke, train, loss or evaluate")
    if args.stage.startswith("_"):
        worker(stage, args.arm)
        return
    with (stock.OUTPUT / "run.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("Another Ministral run holds the development lock") from error
        if stage in stages[-2:]:
            review(stage)
            return
        command = [trial.SANDBOX, "-p", trial.OFFLINE, str(stock.PYTHON), "-B", str(Path(__file__).resolve()), f"_{stage}"]
        if args.arm:
            command.extend(("--arm", args.arm))
        folder = OUTPUT / args.arm if args.arm else OUTPUT
        env = trial.settings(folder, offline=True)
        env["PYTHONPATH"] = str(stock.ASSETS / "decoder")
        trial.run_logged(command, folder / f"{stage}.log", env)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Paused. Evaluation keeps saved replies and training keeps its attempt files.", file=sys.stderr)
        sys.exit(130)
    except (KeyError, OSError, TypeError, ValueError, RuntimeError) as error:
        print(f"Ministral augmentation: {error}", file=sys.stderr)
        sys.exit(1)
