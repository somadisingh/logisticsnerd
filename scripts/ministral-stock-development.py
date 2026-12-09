"""Compare stock Ministral prompts on the frozen LogisticsNerd development suite."""

import argparse
import fcntl
from importlib.metadata import version
from importlib.util import module_from_spec, spec_from_file_location
import json
from math import ceil
from pathlib import Path
import platform
import random
import sys
from time import perf_counter

import local_ai_qlora as trial
import local_ai_retrieval as retrieval
from local_ai_workflow_guard import parse_untrusted_reply


SPEC = spec_from_file_location("workflow_development", Path(__file__).with_name("local-ai-development.py"))
development = module_from_spec(SPEC)
SPEC.loader.exec_module(development)
ASSETS = trial.EXPANDED_RUN
PYTHON = trial.DEFAULT_ASSETS / "venv/bin/python"
OUTPUT = ASSETS.with_name("ministral-stock-development")
PROMPTS = ("original", "expanded")
MAX_SEQUENCE = 2048
read_json = trial.bench.read_json
write_json = trial.bench.write_json


def verify_assets():
    model = ASSETS / "model"
    checkpoint = read_json(ASSETS / "checkpoint.json")
    if (checkpoint["model"], checkpoint["revision"], checkpoint["shardsSha256"], checkpoint["tokenizerFiles"]) != (
        trial.MINISTRAL, trial.MINISTRAL_REVISION, trial.MINISTRAL_SHARDS, trial.MINISTRAL_TOKENIZER
    ):
        raise ValueError("The existing Ministral checkpoint does not match the pinned model")
    for name, expected in trial.MINISTRAL_TOKENIZER.items():
        path = model / name
        if name == "tokenizer_config.json":
            original = Path(checkpoint["tokenizerSource"]) / name
            development.read_pinned(original, expected)
            development.read_pinned(path, checkpoint["runtimeTokenizerConfigSha256"])
            if read_json(path) != {**read_json(original), "fix_mistral_regex": False}:
                raise ValueError("The existing runtime tokenizer configuration differs")
        else:
            development.read_pinned(path, expected)
    if {path.name for path in model.glob("model*.safetensors")} != trial.MINISTRAL_SHARDS.keys():
        raise ValueError("Expected exactly the two stock Ministral shards")
    trial.verify_ministral_weights(ASSETS, PYTHON, allow_download=False)
    return checkpoint


def prepared_batches(suite, articles):
    return {prompt: list(development.prepare_inputs(suite, articles, prompt, "original")) for prompt in PROMPTS}


def prepare_runtime(model, batches, tokenizer):
    from llguidance import LLMatcher

    vocabulary = trial.grammar_tokenizer(tokenizer._tokenizer, model, tokenizer.eos_token_ids)
    guide_grammars, case_grammars = {}, {}
    tokens = {}
    for prompt, rows in batches.items():
        tokens[prompt] = {}
        for row in rows:
            prefix = trial.generation_prompt(tokenizer, row["messages"])
            if len(prefix) + trial.MAX_REPLY > MAX_SEQUENCE:
                raise ValueError(f"{prompt}/{row['caseId']} exceeds the {MAX_SEQUENCE}-token comparison budget")
            tokens[prompt][row["caseId"]] = prefix
            guides = tuple(guide["id"] for guide in json.loads(row["messages"][1]["content"])["guides"])
            if guides not in guide_grammars:
                grammar = trial.case_grammar(list(guides))
                sample = retrieval.encode({"answer": "Check the record.", "decision": "refresh", "steps": [], "sourceIds": list(guides)})
                sample_ids = tokenizer.encode(sample, add_special_tokens=False)
                matcher = LLMatcher(vocabulary, grammar)
                if not matcher.consume_tokens(sample_ids) or not matcher.is_accepting():
                    raise ValueError(f"The pinned decoder rejected the schema for {row['caseId']}")
                if not guide_grammars:
                    trial.check_decoder(vocabulary, grammar, tokenizer, sample_ids, sample)
                guide_grammars[guides] = grammar
            case_grammars[row["caseId"]] = guide_grammars[guides]
    return tokens, vocabulary, case_grammars


def run_spec(checkpoint, suite):
    sources = (Path(__file__), Path(development.__file__), Path(trial.__file__), Path(retrieval.__file__),
               Path(parse_untrusted_reply.__code__.co_filename), Path(development.normalize_facts.__code__.co_filename))
    packages = {name: version(name) for name in ("mlx", "mlx-lm", "llguidance", "transformers", "tokenizers")}
    if (packages["mlx-lm"], packages["llguidance"]) != (trial.MLX_LM, trial.DECODER):
        raise ValueError("Use the existing pinned MLX LM and LLGuidance environment")
    return {"suiteId": suite["suiteId"], "suiteSha256": development.SUITE_SHA256, "rubricSha256": development.RUBRIC_SHA256,
            "guideSha256": suite["knowledgeSha256"], "checkpoint": checkpoint, "adapter": None,
            "temperature": 0, "seed": trial.SEED, "maxReplyTokens": trial.MAX_REPLY, "maxSequenceTokens": MAX_SEQUENCE,
            "decoder": "llguidance-per-case-schema", "packages": packages, "python": platform.python_version(),
            "host": platform.platform(), "sourceSha256": {p.name: trial.bench.file_digest(p) for p in sources}}


def generation(model, tokenizer, prefix, vocabulary, grammar, sampler):
    import mlx.core as mx
    from mlx_lm import stream_generate

    mx.reset_peak_memory()
    started = perf_counter()
    first = None
    text = []
    response = None
    processor = trial.constrained_logits(vocabulary, grammar)
    for response in stream_generate(model, tokenizer, prefix, max_tokens=trial.MAX_REPLY, sampler=sampler,
                                    logits_processors=[processor]):
        if response.text and first is None:
            first = (perf_counter() - started) * 1000
        text.append(response.text)
    if response is None or response.finish_reason not in ("stop", "length"):
        raise RuntimeError("Generation finished without a terminal record")
    return {"raw": "".join(text), "firstTextMs": round(first, 3) if first is not None else None,
            "elapsedMs": round((perf_counter() - started) * 1000, 3), "promptTokens": len(prefix),
            "outputTokens": response.generation_tokens, "finishReason": response.finish_reason, "mlxPeakBytes": mx.get_peak_memory()}


def saved_replies(folder, inputs):
    replies = {}
    for row in inputs:
        case = row["caseId"]
        path = folder / "answers" / f"{case}.json"
        if path.exists():
            saved = read_json(path)
            if saved["caseId"] != case or saved["inputSha256"] != row["inputSha256"] or not isinstance(saved["raw"], str):
                raise ValueError(f"Saved reply does not match the frozen input at {path}")
            replies[case] = saved
    return replies


def latency_percentiles(replies, field):
    milliseconds = sorted(row[field] for row in replies if row[field] is not None)
    return {"samples": len(milliseconds), **{label: milliseconds[ceil(len(milliseconds) * fraction) - 1] if milliseconds else None
            for label, fraction in (("p50Ms", 0.5), ("p95Ms", 0.95))}}


def summarize(cases, replies):
    by_decision = {}
    counts = dict.fromkeys(("validSchema", "correctDecision", "citationsInContext", "requiredCitationsPresent", "lengthLimited"), 0)
    for case, reply in zip(cases, replies, strict=True):
        parsed = parse_untrusted_reply(reply["raw"])
        expected = case["rubric"]["decision"]
        counter = by_decision.setdefault(expected, {"count": 0, "correct": 0})
        counter["count"] += 1
        if parsed is not None:
            ids = set(parsed["sourceIds"])
            correct = parsed["decision"] == expected
            counter["correct"] += correct
            counts["validSchema"] += 1
            counts["correctDecision"] += correct
            counts["citationsInContext"] += ids <= set(case["suppliedGuideIds"])
            counts["requiredCitationsPresent"] += set(case["rubric"]["requiredSourceIds"]) <= ids
        counts["lengthLimited"] += reply["finishReason"] == "length"
    warmed = [row for row in replies if not row["firstCaseAfterLoad"]]
    return {"replies": len(replies), **counts, "byDecision": by_decision,
            "firstText": latency_percentiles(replies, "firstTextMs"), "fullReply": latency_percentiles(replies, "elapsedMs"),
            "warmFirstText": latency_percentiles(warmed, "firstTextMs"), "warmFullReply": latency_percentiles(warmed, "elapsedMs"),
            "mlxPeakBytes": max(row["mlxPeakBytes"] for row in replies)}


def worker(output, prompt):
    from mlx_lm.utils import load_config, load_tokenizer

    checkpoint = verify_assets()
    suite, articles = development.load_fixtures()
    batches = prepared_batches(suite, articles)
    spec = run_spec(checkpoint, suite)
    model_path = ASSETS / "model"
    options = {"trust_remote_code": False, "local_files_only": True}
    eos = load_config(model_path).get("eos_token_id")
    tokenizer = load_tokenizer(model_path, options, eos)
    tokens, vocabulary, grammars = prepare_runtime(model_path, batches, tokenizer)
    trial.write_once(output / "run-spec.json", spec)
    for name, rows in batches.items():
        trial.write_lines(output / name / "inputs.jsonl", rows)
        print(f"{name}: {len(rows)} inputs, maximum {max(map(len, tokens[name].values()))} prompt tokens and {trial.MAX_REPLY} reply tokens.")
    if prompt is None:
        print("Tokenizer and decoder preflight passed. No model was loaded for inference.")
        return

    inputs = batches[prompt]
    folder = output / prompt
    replies = saved_replies(folder, inputs)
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
            result = generation(model, tokenizer, tokens[prompt][case], vocabulary, grammars[case], sampler)
            saved = {"caseId": case, "inputSha256": row["inputSha256"], "firstCaseAfterLoad": index == 0, **result}
            write_json(folder / "answers" / f"{case}.json", saved)
            replies[case] = saved
            print(f"{prompt}: {len(replies)}/{len(inputs)} saved {case} ({result['elapsedMs'] / 1000:.1f} s)")
    ordered = [replies[row["caseId"]] for row in inputs]
    trial.write_lines(folder / "raw-replies.jsonl", ({k: row[k] for k in ("caseId", "inputSha256", "raw")} for row in ordered))
    trial.write_once(folder / "summary.json", summarize(suite["cases"], ordered))


def blind_review(output):
    suite, articles = development.load_fixtures()
    batches = prepared_batches(suite, articles)
    variants = {name: saved_replies(output / name, rows) for name, rows in batches.items()}
    if any(len(rows) != len(suite["cases"]) or not (output / name / "summary.json").is_file() for name, rows in variants.items()):
        raise ValueError("Finish both prompt runs before exporting the blind review")
    key_file = output / "blind-review-key.json"
    labels = ("A", "B", "C")
    names = [*PROMPTS, "deterministic"]
    if key_file.exists():
        key = read_json(key_file)
    else:
        randomizer = random.SystemRandom()
        key = {case["id"]: dict(zip(labels, randomizer.sample(names, len(names)), strict=True)) for case in suite["cases"]}
        trial.write_once(key_file, key)
    inputs = {row["caseId"]: row for row in batches["original"]}
    rendered = {row["caseId"]: row["rendered"] for row in development.render_outputs(suite, inputs, dict.fromkeys(inputs))}
    reviews = []
    for case in suite["cases"]:
        case_id = case["id"]
        replies = {name: rows[case_id]["raw"] for name, rows in variants.items()}
        replies["deterministic"] = retrieval.encode(rendered[case_id])
        reviews.append({**case, "guides": [articles[name] for name in case["suppliedGuideIds"]],
                        "replies": {label: replies[key[case_id][label]] for label in labels}, "grades": dict.fromkeys(labels)})
    trial.write_once(output / "blind-review.json", reviews)
    print(f"Blind review packet saved for {len(reviews)} cases. Keep the key and summaries separate until scoring is frozen.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("check", "run", "blind", "_worker"))
    parser.add_argument("--prompt", choices=PROMPTS, help="The prompt to run on the original facts")
    parser.add_argument("--output", type=Path, default=OUTPUT, help="Choose a new result directory to start over")
    args = parser.parse_args()
    if (args.stage == "run" and args.prompt is None) or (args.stage in {"check", "blind"} and args.prompt is not None):
        parser.error("Use --prompt only with run, and choose one prompt per run")
    output = args.output.resolve()
    if output.is_relative_to(ASSETS) or output.is_relative_to(trial.DEFAULT_ASSETS) or output.is_relative_to(trial.MINISTRAL_RUN):
        raise ValueError("Choose a fresh results directory outside the existing trials")
    if args.stage == "_worker":
        worker(output, args.prompt)
        return
    output.mkdir(parents=True, exist_ok=True)
    with (output / "run.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("Another stage is running in this results directory. Run the prompts sequentially.") from error
        if args.stage == "blind":
            blind_review(output)
            return
        if platform.system() != "Darwin" or platform.machine() != "arm64" or not PYTHON.is_file() or not Path(trial.SANDBOX).is_file():
            raise RuntimeError("This run requires Apple Silicon macOS, sandbox-exec, and the existing MLX Python environment")
        command = [trial.SANDBOX, "-p", trial.OFFLINE, "/usr/bin/time", "-l", str(PYTHON), "-B", str(Path(__file__).resolve()),
                   "_worker", "--output", str(output)]
        if args.prompt:
            command.extend(("--prompt", args.prompt))
        env = trial.settings(output, offline=True)
        env["PYTHONPATH"] = str(ASSETS / "decoder")
        trial.run_logged(command, output / f"{args.prompt or 'preflight'}.log", env)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Paused. Repeat the same command to resume from the saved replies.", file=sys.stderr)
        sys.exit(130)
    except (KeyError, OSError, ValueError, RuntimeError) as error:
        print(f"Stock Ministral development: {error}", file=sys.stderr)
        sys.exit(1)
