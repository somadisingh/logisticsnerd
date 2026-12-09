"""Compare normalized facts with the saved original-facts stock Ministral control."""

import argparse
import fcntl
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import platform
from random import SystemRandom
import sys
from time import perf_counter


SPEC = spec_from_file_location("ministral_stock", Path(__file__).with_name("ministral-stock-development.py"))
stock = module_from_spec(SPEC)
SPEC.loader.exec_module(stock)
trial = stock.trial
development = stock.development
CONTROL = stock.OUTPUT / "original"
OUTPUT = stock.OUTPUT / "normalized-facts"
VARIANT = "normalized"
RAW_FIELDS = ("caseId", "inputSha256", "raw")


def comparison_inputs(suite, articles):
    original = list(development.prepare_inputs(suite, articles, "original", "original"))
    normalized = list(development.prepare_inputs(suite, articles, "original", "normalized"))
    if trial.read_lines(CONTROL / "inputs.jsonl") != original:
        raise ValueError("The saved original-facts inputs differ from the frozen control")
    for old, new in zip(original, normalized, strict=True):
        for key in ("caseId", "suiteSha256", "promptVersion"):
            if old[key] != new[key]:
                raise ValueError(f"Comparison input changed {key} for {old['caseId']}")
        old_context = json.loads(old["messages"][1]["content"])
        new_context = json.loads(new["messages"][1]["content"])
        old_context.pop("verifiedFacts")
        new_context.pop("verifiedFacts")
        if old["messages"][0] != new["messages"][0] or old_context != new_context:
            raise ValueError(f"Comparison input changed more than the facts for {old['caseId']}")
    control_replies = stock.saved_replies(CONTROL, original)
    frozen_raw = trial.read_lines(CONTROL / "raw-replies.jsonl")
    if len(control_replies) != len(original) or frozen_raw != [
        {key: answer[key] for key in RAW_FIELDS} for answer in control_replies.values()
    ]:
        raise ValueError("The original-facts run is incomplete or its saved replies differ from the raw export")
    return normalized, control_replies


def write_review(output, suite, articles, control, normalized):
    key_file = output / "blind-review-key.json"
    if key_file.is_file():
        key = stock.read_json(key_file)
    else:
        randomizer = SystemRandom()
        variants = ["original-facts", "normalized-facts"]
        key = {case["id"]: dict(zip(("A", "B"), randomizer.sample(variants, 2), strict=True)) for case in suite["cases"]}
        trial.write_once(key_file, key)
    packet = []
    for case in suite["cases"]:
        case_id = case["id"]
        replies = {"original-facts": control[case_id]["raw"], "normalized-facts": normalized[case_id]["raw"]}
        packet.append({**case, "guides": [articles[name] for name in case["suppliedGuideIds"]],
                       "replies": {label: replies[name] for label, name in key[case_id].items()},
                       "grades": dict.fromkeys(("A", "B"))})
    trial.write_once(output / "blind-review.json", packet)
    print(f"Paired blind review saved for {len(packet)} cases in {output}.")


def worker(output, *, run):
    from mlx_lm.utils import load_config, load_tokenizer

    suite, articles = development.load_fixtures()
    inputs, control_replies = comparison_inputs(suite, articles)
    checkpoint = stock.verify_assets()
    spec = stock.run_spec(checkpoint, suite)
    if spec != stock.read_json(stock.OUTPUT / "run-spec.json"):
        raise ValueError("The runtime, model or harness differs from the frozen stock control")
    model_path = stock.ASSETS / "model"
    options = {"trust_remote_code": False, "local_files_only": True}
    eos = load_config(model_path).get("eos_token_id")
    tokenizer = load_tokenizer(model_path, options, eos)
    tokens, vocabulary, grammars = stock.prepare_runtime(model_path, {VARIANT: inputs}, tokenizer)
    trial.write_once(output / "run-spec.json", {
        **spec, "promptVersion": "original", "factVersion": development.FACT_VERSION,
        "controlRawSha256": trial.bench.file_digest(CONTROL / "raw-replies.jsonl"),
        "comparisonScriptSha256": trial.bench.file_digest(Path(__file__)),
    })
    trial.write_lines(output / "inputs.jsonl", inputs)
    longest = max(map(len, tokens[VARIANT].values()))
    print(f"Matched {len(inputs)} normalized inputs to the original control. Maximum {longest} prompt tokens and {trial.MAX_REPLY} reply tokens.")
    if not run:
        print("Tokenizer and decoder preflight passed. No model was loaded for inference.")
        return

    replies = stock.saved_replies(output, inputs)
    pending = [row for row in inputs if row["caseId"] not in replies]
    if pending:
        import mlx.core as mx
        from mlx_lm import load
        from mlx_lm.sample_utils import make_sampler

        mx.random.seed(trial.SEED)
        started = perf_counter()
        model, tokenizer = load(str(model_path), tokenizer_config=options)
        print(f"Loaded stock model in {perf_counter() - started:.2f} s. Resuming at {len(replies)}/{len(inputs)} replies.")
        sampler = make_sampler(temp=0.0)
        for index, row in enumerate(pending):
            case = row["caseId"]
            metrics = stock.generation(model, tokenizer, tokens[VARIANT][case], vocabulary, grammars[case], sampler)
            answer = {"caseId": case, "inputSha256": row["inputSha256"], "firstCaseAfterLoad": index == 0, **metrics}
            stock.write_json(output / "answers" / f"{case}.json", answer)
            replies[case] = answer
            print(f"normalized: {len(replies)}/{len(inputs)} saved {case} ({metrics['elapsedMs'] / 1000:.1f} s)")
    ordered = [replies[row["caseId"]] for row in inputs]
    trial.write_lines(output / "raw-replies.jsonl", ({key: row[key] for key in RAW_FIELDS} for row in ordered))
    trial.write_once(output / "summary.json", stock.summarize(suite["cases"], ordered))
    write_review(output, suite, articles, control_replies, replies)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("check", "run", "_check", "_run"))
    stage = parser.parse_args().stage
    if stage.startswith("_"):
        worker(OUTPUT, run=stage == "_run")
        return
    if platform.system() != "Darwin" or platform.machine() != "arm64" or not stock.PYTHON.is_file() or not Path(trial.SANDBOX).is_file():
        raise RuntimeError("Use Apple Silicon macOS, sandbox-exec and the existing MLX Python environment")
    with (stock.OUTPUT / "run.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("Another stock Ministral stage is active. Wait before starting this comparison.") from error
        command = [trial.SANDBOX, "-p", trial.OFFLINE, "/usr/bin/time", "-l", str(stock.PYTHON), "-B",
                   str(Path(__file__).resolve()), f"_{stage}"]
        env = trial.settings(OUTPUT, offline=True)
        env["PYTHONPATH"] = str(stock.ASSETS / "decoder")
        trial.run_logged(command, OUTPUT / f"{stage}.log", env)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Paused. Repeat the same run command to resume from saved replies.", file=sys.stderr)
        sys.exit(130)
    except (KeyError, OSError, ValueError, RuntimeError) as error:
        print(f"Stock Ministral normalized facts: {error}", file=sys.stderr)
        sys.exit(1)
