"""Train and compare a corrected-supervision adapter on the audited development split."""

import argparse
import fcntl
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from random import SystemRandom
import re
import sys
from tempfile import mkdtemp
from time import perf_counter

import local_ai_supervision as supervision


SPEC = spec_from_file_location("stock_score", Path(__file__).with_name("score-local-ai-prompts.py"))
scoring = module_from_spec(SPEC)
SPEC.loader.exec_module(scoring)
prompts = scoring.prompts
stock = prompts.stock
trial = stock.trial
development = stock.development
OUTPUT = stock.OUTPUT.with_name("ministral-corrected-supervision")
STEPS = (50, 100)
VARIANTS = ("stock", *(f"iter-{step}" for step in STEPS))
MODEL = stock.ASSETS / "model"
read_json = stock.read_json


def frozen_inputs():
    suite, articles = development.load_fixtures()
    inputs = list(development.prepare_inputs(suite, articles, "original", "normalized"))
    if trial.read_lines(prompts.BASELINE / "inputs.jsonl") != inputs:
        raise ValueError("The saved stock run uses different development inputs")
    base = prompts.complete_replies(prompts.BASELINE, inputs)
    return suite, articles, inputs, base


def preflight(suite, inputs, dataset, spec):
    from mlx_lm.utils import load_config, load_tokenizer

    options = {"trust_remote_code": False, "local_files_only": True}
    eos = load_config(MODEL).get("eos_token_id")
    tokenizer = load_tokenizer(MODEL, options, eos)
    original = Path(spec["checkpoint"]["tokenizerSource"])
    original_tokenizer = load_tokenizer(original, {**options, "fix_mistral_regex": False}, eos)
    splits = trial.token_check(OUTPUT, tokenizer, original_tokenizer)
    tokens, _, _ = stock.prepare_runtime(MODEL, {"stock": inputs}, tokenizer)
    from mlx_lm.tuner.datasets import ChatDataset

    for split, check in splits.items():
        rows = trial.read_lines(OUTPUT / "data" / f"{split}.jsonl")
        dataset_view = ChatDataset(rows, tokenizer, mask_prompt=True)
        lengths = [len(full) - mask for full, mask in map(dataset_view.process, rows)]
        check.update(supervisedTokens=sum(lengths), maxSupervisedTokens=max(lengths))
        if max(lengths) > trial.MAX_REPLY:
            raise ValueError(f"A {split} target exceeds the generation budget")
    trial.write_once(OUTPUT / "token-check.json", {"dataset": dataset, "splits": splits,
        "developmentCases": len(suite["cases"]), "maxDevelopmentPromptTokens": max(map(len, tokens["stock"].values())),
        "checkpoint": spec["checkpoint"]})
    print(f"Verified 96 training masks, 24 validation masks and 44 matched development prompts. No inference ran. {splits}")


def run_training(smoke):
    stage = "smoke" if smoke else "training"
    marker = OUTPUT / f"{stage}-complete.json"
    if marker.is_file():
        print(f"{stage} is complete.")
        return
    if not smoke and not (OUTPUT / "smoke-complete.json").is_file():
        raise ValueError("Complete the training smoke test first")
    prior = read_json(stock.ASSETS / "training-complete.json")
    previous = read_json(Path(prior["adapter"]).parent / "config.json")
    if previous["learning_rate"] != 1e-5 or previous["lora_parameters"]["rank"] != 8 or previous["seed"] != trial.SEED:
        raise ValueError("The previous training reference differs from the matched recipe")
    parent = OUTPUT / stage
    parent.mkdir(exist_ok=True)
    folder = Path(mkdtemp(prefix="attempt-", dir=parent))
    target = folder / "adapter"
    options = {**previous, "model": str(MODEL), "data": str(OUTPUT / ("smoke-data" if smoke else "data")),
        "iters": 2 if smoke else STEPS[-1], "save_every": 2 if smoke else STEPS[0], "adapter_path": str(target)}
    if smoke:
        options.update(steps_per_eval=2, val_batches=1, steps_per_report=1)
    config = folder / "config.json"
    stock.write_json(config, options)
    started = perf_counter()
    trial.run_logged(["/usr/bin/time", "-l", sys.executable, "-B", "-m", "mlx_lm", "lora", "--config", str(config)],
        folder / "training.log", trial.settings(OUTPUT, offline=True))
    files = {"config": target / "adapter_config.json"}
    steps = (2,) if smoke else STEPS
    for step in steps:
        files[str(step)] = target / f"{step:07d}_adapters.safetensors"
    layout = trial.adapter_layout(target / "adapters.safetensors")
    if not layout or any(trial.adapter_layout(files[str(step)]) != layout for step in steps):
        raise ValueError("Saved checkpoint tensor layout differs from the final adapter")
    trial.write_once(marker, {"adapter": str(target), "sha256": {name: trial.bench.file_digest(path) for name, path in files.items()},
        "iterations": options["iters"], "elapsedSeconds": round(perf_counter() - started, 2),
        "learningRate": options["learning_rate"], "rank": options["lora_parameters"]["rank"], "seed": options["seed"]})


def adapter_for(step, folder):
    completed = read_json(OUTPUT / "training-complete.json")
    origin = Path(completed["adapter"])
    target = folder / "adapter"
    target.mkdir(parents=True, exist_ok=True)
    for name, source, key in (("adapter_config.json", "adapter_config.json", "config"),
                              ("adapters.safetensors", f"{step:07d}_adapters.safetensors", str(step))):
        path = target / name
        source = origin / source
        if trial.bench.file_digest(source) != completed["sha256"][key]:
            raise ValueError("A saved adapter file changed")
        if not path.exists() and not path.is_symlink():
            path.symlink_to(source)
        elif not path.is_symlink() or path.resolve() != source.resolve():
            raise ValueError(f"Adapter link does not match {source}")
    return target, completed["sha256"][str(step)]


def measure_loss(step, adapter):
    folder = OUTPUT / (f"iter-{step}" if step else "stock")
    destination = folder / "validation-loss.json"
    if destination.is_file():
        return
    # MLX names the evaluation-only input test.jsonl. These rows are the 24
    # supervision validation examples, separate from the reserved test data.
    data = OUTPUT / "validation-loss-data"
    trial.write_lines(data / "test.jsonl", trial.read_lines(OUTPUT / "data/valid.jsonl"))
    config = folder / "validation-loss-config.json"
    trial.write_once(config, {"model": str(MODEL), "data": str(data), "train": False, "test": True,
        "batch_size": 1, "max_seq_length": trial.MAX_SEQUENCE, "test_batches": -1, "mask_prompt": True,
        "seed": trial.SEED, "adapter_path": str(adapter) if adapter else "", "trust_remote_code": False})
    log = folder / "validation-loss.log"
    trial.run_logged([sys.executable, "-B", "-m", "mlx_lm", "lora", "--config", str(config)], log, trial.settings(OUTPUT, offline=True))
    matches = re.findall(r"Test loss ([\d.]+), Test ppl ([\d.]+)\.", log.read_text(encoding="utf-8"))
    if not matches:
        raise ValueError(f"No measured validation loss in {log}")
    loss, perplexity = map(float, matches[-1])
    trial.write_once(destination, {"rows": supervision.SPLIT_SIZE["valid"], "loss": loss, "perplexity": perplexity,
        "adapterSha256": trial.bench.file_digest(adapter / "adapters.safetensors") if adapter else None,
        "dataSha256": trial.bench.file_digest(data / "test.jsonl")})


def evaluate(step, suite, inputs, spec):
    from mlx_lm.utils import load_config, load_tokenizer

    folder = OUTPUT / f"iter-{step}"
    adapter, adapter_hash = adapter_for(step, folder)
    trial.write_once(folder / "run-spec.json", {**spec, "baseRunAdapter": None, "adapter": str(adapter),
        "adapterSha256": adapter_hash, "adapterConfigSha256": trial.bench.file_digest(adapter / "adapter_config.json"),
        "stockControlSha256": trial.bench.file_digest(prompts.BASELINE / "raw-replies.jsonl"), "iteration": step})
    trial.write_lines(folder / "inputs.jsonl", inputs)
    replies = stock.saved_replies(folder, inputs)
    pending = [row for row in inputs if row["caseId"] not in replies]
    if pending:
        import mlx.core as mx
        from mlx_lm import load
        from mlx_lm.sample_utils import make_sampler

        options = {"trust_remote_code": False, "local_files_only": True}
        tokenizer = load_tokenizer(MODEL, options, load_config(MODEL).get("eos_token_id"))
        prefixes, vocabulary, grammars = stock.prepare_runtime(MODEL, {"adapter": inputs}, tokenizer)
        mx.random.seed(trial.SEED)
        started = perf_counter()
        model, tokenizer = load(str(MODEL), adapter_path=str(adapter), tokenizer_config=options)
        print(f"Loaded iteration {step} in {perf_counter() - started:.2f} s. Resuming at {len(replies)}/{len(inputs)}.")
        sampler = make_sampler(temp=0.0)
        for i, row in enumerate(pending):
            case = row["caseId"]
            metrics = stock.generation(model, tokenizer, prefixes["adapter"][case], vocabulary, grammars[case], sampler)
            answer = {"caseId": case, "inputSha256": row["inputSha256"], "firstCaseAfterLoad": i == 0, **metrics}
            stock.write_json(folder / "answers" / f"{case}.json", answer)
            replies[case] = answer
            print(f"{step}: {len(replies)}/{len(inputs)} {case} ({metrics['elapsedMs'] / 1000:.1f} s)")
    ordered = [replies[row["caseId"]] for row in inputs]
    trial.write_lines(folder / "raw-replies.jsonl", ({key: row[key] for key in prompts.RAW_FIELDS} for row in ordered))
    trial.write_once(folder / "summary.json", stock.summarize(suite["cases"], ordered))


def worker(stage, step):
    suite, articles, inputs, _ = frozen_inputs()
    spec = stock.run_spec(stock.verify_assets(), suite)
    if any(read_json(prompts.BASELINE / "run-spec.json").get(key) != value for key, value in spec.items()):
        raise ValueError("The runtime or model differs from the stock run")
    dataset = supervision.prepare(OUTPUT, suite, articles)
    trial.write_once(OUTPUT / "experiment.json", {"stockSpec": spec, "dataset": dataset, "steps": list(STEPS),
        "scriptSha256": trial.bench.file_digest(Path(__file__))})
    if stage == "check":
        preflight(suite, inputs, dataset, spec)
        return
    verified = read_json(OUTPUT / "token-check.json")
    if verified["dataset"] != dataset or verified["checkpoint"] != spec["checkpoint"]:
        raise ValueError("Run preflight on this dataset and checkpoint before continuing")
    if stage in ("smoke", "train"):
        run_training(smoke=stage == "smoke")
    elif stage == "evaluate":
        evaluate(step, suite, inputs, spec)
    else:
        adapter, _ = adapter_for(step, OUTPUT / f"iter-{step}") if step else (None, None)
        measure_loss(step, adapter)


def review(stage):
    suite, articles, inputs, base = frozen_inputs()
    folders = {"stock": prompts.BASELINE, **{name: OUTPUT / name for name in VARIANTS[1:]}}
    variants = {"stock": base, **{name: prompts.complete_replies(folders[name], inputs) for name in VARIANTS[1:]}}
    cases = suite["cases"]
    destination = OUTPUT / "review"
    key_path = destination / "blind-review-key.json"
    packet_path = destination / "blind-review.json"
    labels = ("A", "B", "C")
    if stage == "blind":
        rng = SystemRandom()
        key = read_json(key_path) if key_path.is_file() else {
            case["id"]: dict(zip(labels, rng.sample(VARIANTS, 3), strict=True)) for case in cases}
        trial.write_once(key_path, key)
        packet = [{**case, "guides": [articles[guide] for guide in case["suppliedGuideIds"]],
                   "replies": {label: variants[key[case["id"]][label]][case["id"]]["raw"] for label in labels},
                   "grades": dict.fromkeys(labels)} for case in cases]
        trial.write_once(packet_path, packet)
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
            if score["operationalPass"] and score["exactApprovedCode"] is False:
                raise ValueError(f"Complete checklist contradicts the exact-code check for {cid}/{label}")
            scores[name].append(score)
    metrics = {name: scoring.summarize(scores[name], read_json(folder / "summary.json")) for name, folder in folders.items()}
    trial.write_once(destination / "scored.json", {"metrics": metrics, "cases": scores,
        "gradesSha256": trial.bench.file_digest(grade_path), "packetSha256": trial.bench.file_digest(packet_path)})
    for name, values in metrics.items():
        print(name, values["overall"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stages = ("check", "smoke", "train", "evaluate", "loss", "blind", "score")
    parser.add_argument("stage", choices=(*stages, *(f"_{name}" for name in stages[:5])))
    parser.add_argument("--step", type=int, choices=(0, *STEPS))
    args = parser.parse_args()
    stage = args.stage.removeprefix("_")
    if (stage in {"evaluate", "loss"}) != (args.step is not None) or (stage == "evaluate" and args.step == 0):
        parser.error("Specify --step with evaluate or loss (0 measures stock loss only)")
    if args.stage.startswith("_"):
        worker(stage, args.step)
        return
    with (stock.OUTPUT / "run.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("Another Ministral run holds the development lock") from error
        if stage in ("blind", "score"):
            review(stage)
            return
        command = [trial.SANDBOX, "-p", trial.OFFLINE, str(stock.PYTHON), "-B", str(Path(__file__).resolve()), f"_{stage}"]
        if args.step is not None:
            command.extend(("--step", str(args.step)))
        env = trial.settings(OUTPUT, offline=True)
        env["PYTHONPATH"] = str(stock.ASSETS / "decoder")
        log = f"{stage}-{args.step}.log" if args.step is not None else f"{stage}.log"
        trial.run_logged(command, OUTPUT / log, env)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Paused. Evaluation keeps saved replies. An interrupted training attempt remains available for review.", file=sys.stderr)
        sys.exit(130)
    except (KeyError, OSError, TypeError, ValueError, RuntimeError) as error:
        print(f"Corrected Ministral adapter: {error}", file=sys.stderr)
        sys.exit(1)
