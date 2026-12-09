"""Test revised prompts against the saved normalized-facts Ministral control."""

import argparse
import fcntl
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import random
import re
import sys
from time import perf_counter


SPEC = spec_from_file_location("ministral_stock", Path(__file__).with_name("ministral-stock-development.py"))
stock = module_from_spec(SPEC)
SPEC.loader.exec_module(stock)
trial = stock.trial
development = stock.development
BASELINE = stock.OUTPUT / "normalized-facts"
OUTPUT = stock.OUTPUT / "prompt-iterations"
PROMPTS = development.BUNDLE / "prompts"
RAW_FIELDS = ("caseId", "inputSha256", "raw")


def inputs_for(suite, articles, name):
    baseline = list(development.prepare_inputs(suite, articles, "original", "normalized"))
    if trial.read_lines(BASELINE / "inputs.jsonl") != baseline:
        raise ValueError("Normalized inputs differ from the saved control")
    system = (PROMPTS / f"{name}.txt").read_text(encoding="utf-8").strip()
    if not system or system == baseline[0]["messages"][0]["content"]:
        raise ValueError("Expected a new nonempty system prompt")
    revised = []
    for row in baseline:
        fields = {key: value for key, value in row.items() if key != "inputSha256"}
        fields["promptVersion"] = name
        fields["messages"] = [{"role": "system", "content": system}, row["messages"][1]]
        revised.append({**fields, "inputSha256": stock.retrieval.digest(stock.retrieval.encode(fields).encode())})
    return baseline, revised


def complete_replies(folder, inputs):
    replies = stock.saved_replies(folder, inputs)
    if len(replies) != len(inputs) or not (folder / "summary.json").is_file():
        raise ValueError(f"Finish the run in {folder} before creating a review")
    if trial.read_lines(folder / "raw-replies.jsonl") != [
        {key: reply[key] for key in RAW_FIELDS} for reply in replies.values()
    ]:
        raise ValueError(f"Saved replies differ from the raw export in {folder}")
    return replies


def worker(name):
    import mlx.core as mx
    from mlx_lm import load
    from mlx_lm.sample_utils import make_sampler
    from mlx_lm.utils import load_config, load_tokenizer

    suite, articles = development.load_fixtures()
    baseline, inputs = inputs_for(suite, articles, name)
    complete_replies(BASELINE, baseline)
    spec = stock.run_spec(stock.verify_assets(), suite)
    previous = stock.read_json(BASELINE / "run-spec.json")
    if any(previous.get(key) != value for key, value in spec.items()):
        raise ValueError("Model, runtime or decoder differs from the normalized control")
    path = stock.ASSETS / "model"
    options = {"trust_remote_code": False, "local_files_only": True}
    eos = load_config(path).get("eos_token_id")
    tokenizer = load_tokenizer(path, options, eos)
    tokens, vocabulary, grammars = stock.prepare_runtime(path, {name: inputs}, tokenizer)
    tokens = tokens[name]
    folder = OUTPUT / name
    trial.write_once(folder / "run-spec.json", {**spec, "factVersion": development.FACT_VERSION,
        "promptVersion": name, "promptSha256": trial.bench.file_digest(PROMPTS / f"{name}.txt"),
        "controlRawSha256": trial.bench.file_digest(BASELINE / "raw-replies.jsonl"),
        "comparisonScriptSha256": trial.bench.file_digest(Path(__file__))})
    trial.write_lines(folder / "inputs.jsonl", inputs)
    print(f"{name}: matched {len(inputs)} inputs. Max {max(map(len, tokens.values()))} prompt tokens, {trial.MAX_REPLY} reply tokens.")
    replies = stock.saved_replies(folder, inputs)
    pending = [row for row in inputs if row["caseId"] not in replies]
    if pending:
        mx.random.seed(trial.SEED)
        started = perf_counter()
        model, tokenizer = load(str(path), tokenizer_config=options)
        print(f"Loaded stock model in {perf_counter() - started:.2f} s. Resuming at {len(replies)}/{len(inputs)} replies.")
        sampler = make_sampler(temp=0.0)
        for index, row in enumerate(pending):
            case = row["caseId"]
            measurements = stock.generation(model, tokenizer, tokens[case], vocabulary, grammars[case], sampler)
            answer = {"caseId": case, "inputSha256": row["inputSha256"], "firstCaseAfterLoad": index == 0, **measurements}
            stock.write_json(folder / "answers" / f"{case}.json", answer)
            replies[case] = answer
            print(f"{name}: {len(replies)}/{len(inputs)} saved {case} ({measurements['elapsedMs'] / 1000:.1f} s)")
    ordered = [replies[row["caseId"]] for row in inputs]
    trial.write_lines(folder / "raw-replies.jsonl", ({key: row[key] for key in RAW_FIELDS} for row in ordered))
    trial.write_once(folder / "summary.json", stock.summarize(suite["cases"], ordered))


def blind(names):
    suite, articles = development.load_fixtures()
    baseline, _ = inputs_for(suite, articles, names[0])
    variants = {"control": complete_replies(BASELINE, baseline)}
    for name in names:
        _, inputs = inputs_for(suite, articles, name)
        variants[name] = complete_replies(OUTPUT / name, inputs)
    destination = OUTPUT / ("review-" + "+".join(names))
    key_path = destination / "blind-review-key.json"
    labels = tuple("ABC"[:len(variants)])
    if key_path.is_file():
        key = stock.read_json(key_path)
    else:
        rng = random.SystemRandom()
        key = {case["id"]: dict(zip(labels, rng.sample(list(variants), len(variants)), strict=True)) for case in suite["cases"]}
        trial.write_once(key_path, key)
    packet = []
    for case in suite["cases"]:
        case_id = case["id"]
        packet.append({**case, "guides": [articles[guide] for guide in case["suppliedGuideIds"]],
            "replies": {label: variants[key[case_id][label]][case_id]["raw"] for label in labels},
            "grades": dict.fromkeys(labels)})
    trial.write_once(destination / "blind-review.json", packet)
    print(f"Saved blind review in {destination}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("run", "blind", "_run"))
    parser.add_argument("names", nargs="+")
    args = parser.parse_args()
    names = args.names
    if len(names) not in ((1, 2) if args.stage == "blind" else (1,)) or len(set(names)) != len(names):
        parser.error("Choose one prompt per run and one or two distinct prompts per review")
    if any(not re.fullmatch(r"[a-z][a-z0-9-]{0,40}", name) or name == "control" for name in names):
        parser.error("Choose a named prompt from the prompt directory")
    if args.stage == "_run":
        worker(names[0])
        return
    with (stock.OUTPUT / "run.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("Another stock Ministral stage is already active") from error
        if args.stage == "blind":
            blind(names)
            return
        command = [trial.SANDBOX, "-p", trial.OFFLINE, "/usr/bin/time", "-l", str(stock.PYTHON), "-B",
                   str(Path(__file__).resolve()), "_run", names[0]]
        env = trial.settings(OUTPUT / names[0], offline=True)
        env["PYTHONPATH"] = str(stock.ASSETS / "decoder")
        trial.run_logged(command, OUTPUT / names[0] / "run.log", env)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Paused. Repeat the same run to resume from saved replies.", file=sys.stderr)
        sys.exit(130)
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        print(f"Stock Ministral prompt test: {error}", file=sys.stderr)
        sys.exit(1)
