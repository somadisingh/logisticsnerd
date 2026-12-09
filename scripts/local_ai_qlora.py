"""Prepare and run matched offline QLoRA trials on Apple Silicon."""

import argparse
from collections import Counter
from copy import deepcopy
import fcntl
from hashlib import file_digest
from importlib.metadata import version
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import os
import platform
import random
import re
import statistics
import subprocess
import sys
from tempfile import mkdtemp
from time import perf_counter

import local_ai_retrieval as retrieval


SPEC = spec_from_file_location("benchmark_local_ai", Path(__file__).with_name("benchmark-local-ai.py"))
bench = module_from_spec(SPEC)
SPEC.loader.exec_module(bench)

DATA = bench.BUNDLE / "adapter-cases.jsonl"
FRESH_TEST = bench.BUNDLE / "adapter-matched-test.jsonl"
EXPANDED_DATA = bench.BUNDLE / "adapter-expanded-cases.jsonl"
DEFAULT_ASSETS = bench.ROOT / ".local-planning/local-ai/gemma-qlora"
DEFAULT_RUN = DEFAULT_ASSETS.with_name("gemma-qlora-aligned")
MINISTRAL_RUN = DEFAULT_ASSETS.with_name("ministral-qlora")
EXPANDED_RUN = DEFAULT_ASSETS.with_name("ministral-qlora-expanded")
MODEL = "mlx-community/gemma-4-12B-it-4bit"
REVISION = "73bcf09092aa277861d5a191b989b666f7f32e8f"
MINISTRAL = "mlx-community/Ministral-3-8B-Instruct-2512-4bit"
MINISTRAL_REVISION = "182f003f01daa75f9de0f2c4d379722fd0bc1c61"
MINISTRAL_TOKENIZER = {
    "chat_template.jinja": "215fb003a8e13d40e26587f89951f26eac71bb32ddeac209bcbb8161df9e315f",
    "config.json": "390032313a9203fb1dfadfadd75bdceb46ea5409878c88cf34b96cd3739d6f28",
    "generation_config.json": "e0923390059f84a9180b00e5501778acc45ea9856cd7f2fd68208b360927c677",
    "tokenizer.json": "286acad9b0e27fce778ac429763536accf618ccb6ed72963b6f94685e531c5c7",
    "tokenizer_config.json": "54b6ee53caf87c338527472386b6adcc4253bf48b93cc9c27fe1d25db4ff36fc",
}
MINISTRAL_SHARDS = {
    "model-00001-of-00002.safetensors": "0b7c0de8f4da647f054095add6d93c1cfdd7f7f38128ecb666ebace634169aa6",
    "model-00002-of-00002.safetensors": "aa49bdcf4394ab16f0cbd45b750313978073f514da8b56e802ee3c7568b3a865",
}
MLX_LM = "0.32.2"
DECODER = "1.9.1"
DECODER_WHEEL = "llguidance-1.9.1-cp39-abi3-macosx_11_0_arm64.whl"
DECODER_HASH = "a942487cd6221b793df3a11450881a6c9d25a45460a900c56d99b682633c45fe"
DECODER_URL = "https://files.pythonhosted.org/packages/6e/6e/f4acb8bd966e3533ebc888eeb7854482ece71668e002401a41bbfe37dd07/"
TEST_COUNT = 16
EARLY_ITERATIONS = (20, 40, 60)
EXPANDED_ITERATIONS = (100, 200, 300, 400, 500)
SEED = 41
MAX_SEQUENCE = 1536
MAX_REPLY = 384
SANDBOX = "/usr/bin/sandbox-exec"
OFFLINE = "(version 1) (allow default) (deny network*)"
SYSTEM = """You are the read-only LogisticsNerd guide. Use the verified values and current guides supplied with the question.
Preserve quantities, IDs, and the selected order. Explain the next actions and prerequisites. Ask which item or reference is missing before advising a change. Refresh stale data or reconcile an uncertain submission before deciding. Explain an unsupported feature and the available alternative. You have no action tools. Do not imply a record changed or invent a commitment. If the user requests code and a verified local snippet is supplied, include it in a fenced block in the answer. Cite only the supplied guide IDs.
Return one JSON object with decision, answer, steps, and sourceIds. Use guide for a supported workflow with enough information (including a safe smaller quantity), clarify for missing details, refresh for stale data or uncertain submission, and unsupported for an unavailable feature. Use at most four steps."""
EXPANDED_SYSTEM = """Give read-only LogisticsNerd guidance using verified facts and the supplied release guides. Preserve exact IDs, quantities, and units. You have no action tools.
Use refresh when a decision depends on old or unconfirmed state, or a submission may already have saved. First name the record or view to check and the conditions for a safe retry. Preserve a physical delivery reference for the same goods. A PO line ID identifies the purchase line, not the delivery. Purchase progress shows aggregates, not proof of one exact delivery. After a failed order switch, confirm the intended selection before using its quantities.
Use clarify for a missing fact needed to choose a record, field or next step. Ask one focused question before any instructions that depend on the answer. For a bare amount, distinguish a supplier unit quote from a carrier charge. Never invent a tracking, label or delivery reference.
Use unsupported for a requested action unavailable in the current workspace. Give the supported alternative. Use guide for supported steps or an explanation with enough facts, including a known cap or a supported partial shipment. Separate unreceived goods and unreserved stock from units ready to plan. Use each draft's own carrier, dispatch date and tracking or existing label reference. Apply current guide prerequisites before suggesting a commit.
Return only the response JSON with decision, answer, steps and sourceIds. Cite only supplied guide IDs and use at most four concrete steps. If asked for code and an approvedSnippet is supplied, place it verbatim in a fenced block inside answer. Explain its result using the verified facts."""


def write_once(path, value):
    if path.exists():
        if bench.read_json(path) != value:
            raise ValueError(f"{path} has different inputs. Select a new --output directory.")
    else:
        bench.write_json(path, value)


def read_lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_lines(path, rows):
    content = "".join(retrieval.encode(row) + "\n" for row in rows)
    if path.exists():
        if path.read_text(encoding="utf-8") != content:
            raise ValueError(f"{path} differs from the frozen data.")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(path)


def assemble(model_key="gemma", *, expanded=False):
    bundle = retrieval.load_bundle(bench.BUNDLE, "holdout")
    articles = {guide["id"]: guide for guide in bundle["articles"]}
    heldout_questions = {retrieval.phrase(case["question"]) for case in bundle["cases"]}
    original = read_lines(DATA)
    fresh = read_lines(FRESH_TEST)
    prior_questions = {retrieval.phrase(case["question"]) for case in original}
    fresh_questions = {retrieval.phrase(case["question"]) for case in fresh}
    if len(fresh_questions) != TEST_COUNT or fresh_questions & prior_questions:
        raise ValueError("Fresh questions must be distinct from one another and the previous trial.")
    if Counter(case["decision"] for case in fresh) != dict.fromkeys(retrieval.MODES, TEST_COUNT // 4):
        raise ValueError("The fresh test set must cover all four decisions equally.")
    if expanded:
        cases = read_lines(EXPANDED_DATA)
        novel_questions = [retrieval.phrase(row["question"]) for row in cases]
        if len(set(novel_questions)) != len(novel_questions) or set(novel_questions) & (prior_questions | fresh_questions):
            raise ValueError("Expanded questions must be distinct from each other and the old trial questions.")
        for split in ("train", "valid", "test"):
            group = Counter(case["decision"] for case in cases if case["split"] == split)
            if set(group) != set(retrieval.MODES) or len(set(group.values())) != 1:
                raise ValueError(f"Expanded {split} must cover all four decisions equally.")
        cases.extend(expanded_diagnostic(row) for row in fresh)
    else:
        cases = [case for case in original if case["split"] != "test"] + fresh
    split_counts = Counter(row["split"] for row in cases)
    expected_counts = {"train": 96, "valid": 24, "test": 24, "diagnostic": TEST_COUNT} if expanded else {
        "train": 52, "valid": 8, "test": TEST_COUNT}
    if split_counts != expected_counts:
        raise ValueError(f"Unexpected dataset counts: {split_counts}")
    if len({case["id"] for case in cases}) != len(cases):
        raise ValueError("Case IDs must be unique")
    families = {split: {case["family"] for case in cases if case["split"] == split} for split in split_counts}
    if sum(map(len, families.values())) != len(set.union(*families.values())):
        raise ValueError("A scenario family appears in more than one split")

    data = {split: [] for split in expected_counts}
    for case in cases:
        if case["releaseId"] != bundle["releaseId"] or case["decision"] not in retrieval.MODES:
            raise ValueError(f"Invalid release or decision in {case['id']}")
        ids = case["guideIds"]
        if not ids or len(set(ids)) != len(ids) or not set(ids) <= articles.keys():
            raise ValueError(f"Invalid guide IDs in {case['id']}")
        if retrieval.phrase(case["question"]) in heldout_questions:
            raise ValueError(f"Existing benchmark question appears in {case['id']}")
        if expanded and case["split"] != "diagnostic":
            for source in case["evidenceFiles"]:
                resolved = (bench.ROOT / source).resolve()
                if not resolved.is_relative_to(bench.ROOT) or not resolved.is_file():
                    raise ValueError(f"Invalid evidence file in {case['id']}: {source}")
        prompt = {
            "screen": case["screen"], "question": case["question"], "verifiedFacts": case["verifiedFacts"],
            "guides": [{"id": i, "steps": articles[i]["steps"], "constraints": articles[i]["constraints"]} for i in ids],
        }
        messages = [{"role": "system", "content": EXPANDED_SYSTEM if expanded else SYSTEM},
                    {"role": "user", "content": retrieval.encode(prompt)}]
        if case["split"] in ("test", "diagnostic"):
            if "target" in case or not case["mustCover"] or not case["mustAvoid"]:
                raise ValueError(f"Invalid test checklist in {case['id']}")
            data[case["split"]].append({"id": case["id"], "messages": messages, "expectedDecision": case["decision"],
                                        "guideIds": ids, "mustCover": case["mustCover"], "mustAvoid": case["mustAvoid"]})
        else:
            target = retrieval.encode(case["target"])
            parsed = retrieval.parse_reply(target)
            if parsed is None or parsed["decision"] != case["decision"] or not set(parsed["sourceIds"]) <= set(ids):
                raise ValueError(f"Invalid training answer in {case['id']}")
            snippet = case["verifiedFacts"].get("approvedSnippet") if expanded else None
            if snippet and f"```python\n{snippet}\n```" not in parsed["answer"]:
                raise ValueError(f"Missing verbatim approved snippet in {case['id']}")
            data[case["split"]].append({"messages": [*messages, {"role": "assistant", "content": target}]})
    model, revision, alignment = (MINISTRAL, MINISTRAL_REVISION, "native-ministral-v1") if model_key == "ministral" else (
        MODEL, REVISION, "no-thinking-v1")
    manifest = {
        "caseFileSha256": bench.file_digest(EXPANDED_DATA if expanded else DATA), "knowledgeSha256": bundle["manifestSha256"],
        "freshCasesSha256": bench.file_digest(FRESH_TEST), "templateAlignment": alignment,
        "dataSha256": retrieval.digest(retrieval.encode(data).encode()), "releaseId": bundle["releaseId"],
        "counts": dict(split_counts), "model": model, "revision": revision, "mlxLm": MLX_LM, "seed": SEED,
        "generation": {"maxTokens": MAX_REPLY, "temperature": 0, "thinking": False,
                       "llguidance": DECODER, "schema": retrieval.RESPONSE_SCHEMA},
    }
    if expanded:
        manifest["profile"] = "expanded-v1"
        manifest["checkpoints"] = list(EXPANDED_ITERATIONS)
    return data, manifest


def expanded_diagnostic(case):
    row = {**case, "split": "diagnostic"}
    if row["id"] == "aligned-old-view-dispatch-after-switch":
        row["question"] = "I tried to switch orders and the switch itself failed. The old row said twelve. Is eight safe to send from the intended order?"
        row["verifiedFacts"] = {"intendedOrder": "QA-O620", "previousOrder": "QA-O619", "visibleOldCap": 12,
                                "requested": 8, "switchFailed": True}
        row["mustCover"] = ["Reselect QA-O620 and confirm it loaded. A failed switch restores the prior selection.",
                            "Wait for its current reservations and Available to plan before deciding."]
    if row["id"] == "aligned-split-sourcing-filtered-line":
        row["decision"] = "guide"
    return row


def prepare(output, model_key="gemma", *, expanded=False):
    data, manifest = assemble(model_key, expanded=expanded)
    write_once(output / "dataset.json", manifest)
    for split in ("train", "valid"):
        write_lines(output / "data" / f"{split}.jsonl", data[split])
    write_lines(output / "test-cases.jsonl", data["test"])
    if expanded:
        write_lines(output / "diagnostic-cases.jsonl", data["diagnostic"])
    return manifest


def expanded_run(output):
    return bench.read_json(output / "dataset.json").get("profile") == "expanded-v1"


def evaluation_cases(output, *, final=False):
    filename = "diagnostic-cases.jsonl" if expanded_run(output) and not final else "test-cases.jsonl"
    return read_lines(output / filename)


def run_logged(command, path, env):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as log:
        with subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, errors="replace") as process:
            try:
                for line in process.stdout:
                    print(line, end="", flush=True)
                    log.write(line)
                    log.flush()
            except KeyboardInterrupt:
                if process.poll() is None:
                    process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                raise
            if process.wait():
                raise RuntimeError(f"Command failed. See {path}")


def settings(output, *, offline):
    return {**os.environ, "PYTHONUNBUFFERED": "1", "HF_HOME": str(output / "hf-cache"),
            "HF_HUB_DISABLE_TELEMETRY": "1", "HF_HUB_OFFLINE": str(int(offline)),
            "TRANSFORMERS_OFFLINE": str(int(offline))}


def prepare_model(output, assets):
    source = assets / "model"
    if bench.read_json(assets / "provisioned.json") != {"model": MODEL, "revision": REVISION, "mlxLm": MLX_LM}:
        raise ValueError("The completed trial must supply the pinned Gemma checkpoint and MLX environment.")
    config = bench.read_json(source / "config.json")
    if config["model_type"] != "gemma4_unified" or config["quantization"]["bits"] != 4:
        raise ValueError("Expected the 4-bit Gemma 4 unified checkpoint.")
    model = output / "model"
    model.mkdir(exist_ok=True)
    index = bench.read_json(source / "model.safetensors.index.json")
    shards = set(index["weight_map"].values())
    filenames = shards | {"config.json", "model.safetensors.index.json", "tokenizer.json", "tokenizer_config.json",
                          "generation_config.json"}
    for name in sorted(filenames):
        origin = source / name
        link = model / name
        if Path(name).name != name or not origin.is_file():
            raise ValueError(f"Cached checkpoint file is missing or invalid: {origin}")
        if not link.is_symlink() and not link.exists():
            link.symlink_to(origin)
        elif not link.is_symlink() or link.resolve() != origin.resolve():
            raise ValueError(f"Unexpected checkpoint link: {link}")

    original = (source / "chat_template.jinja").read_text(encoding="utf-8")
    anchor = "{{- '<|turn>' + role + '\\n' }}"
    if original.count(anchor) != 1:
        raise ValueError("The pinned Gemma template has an unexpected assistant turn header.")
    # MLX's tokenizer wrapper detects reasoning support and defaults to thinking on.
    # This trial serves with thinking off, so force that mode for the training dataset too.
    aligned = "{%- set enable_thinking = false -%}\n" + original.replace(anchor, anchor + """
        {%- if role == 'model' and loop.last and not enable_thinking | default(false) -%}
            {{- '<|channel>thought\\n<channel|>' -}}
        {%- endif -%}""", 1)
    template = model / "chat_template.jinja"
    if template.is_symlink():
        raise ValueError(f"The corrected template must be a standalone file: {template}")
    if template.exists() and template.read_text(encoding="utf-8") != aligned:
        raise ValueError(f"The corrected template differs from the saved trial: {template}")
    if not template.exists():
        temporary = template.with_suffix(".tmp")
        temporary.write_text(aligned, encoding="utf-8")
        temporary.replace(template)
    write_once(output / "checkpoint.json", {
        "assets": str(assets), "revision": REVISION,
        "originalTemplateSha256": bench.file_digest(source / "chat_template.jinja"),
        "alignedTemplateSha256": bench.file_digest(template),
        "configSha256": bench.file_digest(source / "config.json"),
        "tokenizerSha256": bench.file_digest(source / "tokenizer.json"),
        "shards": {name: (source / name).stat().st_size for name in sorted(shards)},
    })


def download_ministral(output, python, dest, filenames):
    # The Hub's index references an older FP8 upload. Select the two pinned MLX
    # shards directly. MLX LM's single-process loader finds those files by glob.
    download = (
        "import json,sys\n"
        "from huggingface_hub import snapshot_download\n"
        "snapshot_download(repo_id=sys.argv[1], revision=sys.argv[2], local_dir=sys.argv[3], "
        "allow_patterns=json.loads(sys.argv[4]), token=False)\n"
    )
    run_logged([str(python), "-c", download, MINISTRAL, MINISTRAL_REVISION, str(dest), json.dumps(list(filenames))],
               output / "setup.log", settings(output, offline=False))


def prepare_ministral(output, python, *, allow_download, reuse=None):
    source = (reuse or output) / "checkpoint-source"
    if allow_download and any(not (source / name).is_file() for name in MINISTRAL_TOKENIZER):
        download_ministral(output, python, source, MINISTRAL_TOKENIZER)
    model = output / "model"
    model.mkdir(exist_ok=True)
    for name, sha in MINISTRAL_TOKENIZER.items():
        original = source / name
        if bench.file_digest(original) != sha:
            raise ValueError(f"Ministral tokenizer asset failed SHA-256 verification: {original}")
        link = model / name
        if name == "tokenizer_config.json":
            # This pinned tokenizer already contains the corrected pretokenizer
            # pattern. Keep the native regex and disable the generic HF warning.
            write_once(link, {**bench.read_json(original), "fix_mistral_regex": False})
        elif not link.exists() and not link.is_symlink():
            link.symlink_to(original)
        elif not link.is_symlink() or link.resolve() != original.resolve():
            raise ValueError(f"Unexpected tokenizer link: {link}")
    config = bench.read_json(model / "config.json")
    if config["model_type"] != "mistral3" or config["text_config"]["model_type"] != "ministral3" or config["quantization"]["bits"] != 4:
        raise ValueError("Expected the pinned 4-bit Ministral 3 text backbone.")
    write_once(output / "checkpoint.json", {
        "tokenizerSource": str(source), "model": MINISTRAL, "revision": MINISTRAL_REVISION,
        "tokenizerFiles": MINISTRAL_TOKENIZER, "runtimeTokenizerConfigSha256": bench.file_digest(model / "tokenizer_config.json"),
        "shardsSha256": MINISTRAL_SHARDS,
    })
    if reuse:
        for name in MINISTRAL_SHARDS:
            origin = reuse / "model" / name
            link = model / name
            if not origin.is_file():
                raise ValueError(f"The completed Ministral run is missing {origin}.")
            if not link.exists() and not link.is_symlink():
                link.symlink_to(origin)
            elif not link.is_symlink() or link.resolve() != origin.resolve():
                raise ValueError(f"Unexpected shared weight link: {link}")


def verify_ministral_weights(output, python, *, allow_download):
    model = output / "model"
    if allow_download and any(not (model / name).is_file() for name in MINISTRAL_SHARDS):
        download_ministral(output, python, model, MINISTRAL_SHARDS)
    if {path.name for path in model.glob("model*.safetensors")} != MINISTRAL_SHARDS.keys():
        raise ValueError(f"Expected exactly the two pinned Ministral shards in {model}. Run baseline first.")
    fingerprint = {}
    for name, sha in MINISTRAL_SHARDS.items():
        stat = (model / name).stat()
        fingerprint[name] = {"size": stat.st_size, "modifiedNs": stat.st_mtime_ns, "sha256": sha}
    stamp = output / "weights-verified.json"
    if stamp.exists() and bench.read_json(stamp) == fingerprint:
        return
    for name, sha in MINISTRAL_SHARDS.items():
        with (model / name).open("rb") as handle:
            if file_digest(handle, "sha256").hexdigest() != sha:
                raise ValueError(f"Ministral shard failed SHA-256 verification: {model / name}")
    bench.write_json(stamp, fingerprint, replace=True)
    print("Verified both Ministral weight files against the pinned SHA-256 hashes.")


def install_decoder(output, python, wheel=None):
    target = output / "decoder"
    if (target / f"llguidance-{DECODER}.dist-info/METADATA").is_file():
        return
    if wheel is None:
        wheel = output / DECODER_WHEEL
        if not wheel.is_file():
            partial = wheel.with_suffix(".part")
            run_logged(["/usr/bin/curl", "--fail", "--silent", "--show-error", "--location", "--max-time", "120",
                        "--output", str(partial), DECODER_URL + DECODER_WHEEL], output / "setup.log", settings(output, offline=False))
            partial.replace(wheel)
    if bench.file_digest(wheel) != DECODER_HASH:
        raise ValueError(f"LLGuidance wheel failed SHA-256 verification: {wheel}")
    run_logged([str(python), "-m", "pip", "--disable-pip-version-check", "install", "--no-index", "--no-deps",
                "--target", str(target), str(wheel)], output / "setup.log", settings(output, offline=True))


def generation_prompt(tokenizer, messages):
    return tokenizer.apply_chat_template(messages, add_generation_prompt=True, return_dict=False, enable_thinking=False)


def token_check(output, tokenizer, original_tokenizer):
    from mlx_lm.tuner.datasets import ChatDataset

    checks = {}
    for split in ("train", "valid"):
        rows = read_lines(output / "data" / f"{split}.jsonl")
        dataset = ChatDataset(rows, tokenizer, mask_prompt=True)
        sizes = []
        for row_number, row in enumerate(rows, start=1):
            messages = row["messages"]
            full, offset = dataset.process(row)
            inference = generation_prompt(original_tokenizer, messages[:-1])
            if len(full) > MAX_SEQUENCE or offset != len(inference) or full[:offset] != inference:
                raise ValueError(f"Training mask and inference prefix disagree in {split} row {row_number}.")
            answer = messages[-1]["content"]
            decoded = tokenizer.decode(full[offset:], skip_special_tokens=True).strip()
            if decoded != answer or retrieval.parse_reply(decoded) is None:
                raise ValueError(f"The mask does not leave the complete JSON reply in {split} row {row_number}.")
            sizes.append((len(full), row))
        sizes.sort(key=lambda item: item[0], reverse=True)
        checks[split] = {"validated": len(rows), "maxTokens": sizes[0][0]}
        write_lines(output / "smoke-data" / f"{split}.jsonl", [row for _, row in sizes[:2 if split == "train" else 1]])
    return checks


def case_grammar(guide_ids):
    from llguidance import LLMatcher

    schema = deepcopy(retrieval.RESPONSE_SCHEMA)
    properties = schema["properties"]
    # Keep the property order used in the training targets.
    schema["properties"] = {name: properties[name] for name in sorted(properties)}
    properties["answer"]["pattern"] = r"\S"
    properties["steps"]["items"]["pattern"] = r"\S"
    properties["sourceIds"]["items"]["enum"] = guide_ids
    return LLMatcher.grammar_from_json_schema(schema)


def grammar_tokenizer(tokenizer, model, eos_ids):
    from llguidance.hf import from_tokenizer

    config = bench.read_json(model / "config.json")
    return from_tokenizer(tokenizer, n_vocab=config["text_config"]["vocab_size"], eos_token=sorted(eos_ids))


def masked_logits(matcher, eos_token, logits):
    import mlx.core as mx
    import numpy as np

    if matcher.is_accepting():
        # MLX computes one token ahead, including when the prior token is EOS.
        mask = mx.arange(logits.shape[-1]) == eos_token
    else:
        allowed = np.frombuffer(matcher.compute_logit_bias(), dtype=np.uint8) != 0
        if len(allowed) != logits.shape[-1] or not allowed.any():
            raise RuntimeError(f"Invalid decoding mask: {matcher.get_error() or 'empty or mismatched vocabulary'}")
        mask = mx.array(allowed)
    return mx.where(mask, logits, -float("inf"))


def constrained_logits(grammar_tokens, grammar):
    from llguidance import LLMatcher

    matcher = LLMatcher(grammar_tokens, grammar)
    started = False

    def process(tokens, logits):
        nonlocal started
        if started and not matcher.is_accepting() and not matcher.consume_token(tokens[-1].item()):
            raise RuntimeError(f"Constrained decoder rejected a generated token: {matcher.get_error()}")
        started = True
        return masked_logits(matcher, grammar_tokens.eos_token, logits)

    return process


def preflight(output):
    from llguidance import LLMatcher
    from mlx_lm.utils import load_tokenizer

    if version("mlx-lm") != MLX_LM or version("llguidance") != DECODER:
        raise ValueError("The worker is using an unexpected MLX LM or LLGuidance version.")
    checkpoint = bench.read_json(output / "checkpoint.json")
    model = output / "model"
    eos = bench.read_json(model / "config.json").get("eos_token_id")
    tokenizer_options = {"trust_remote_code": False, "local_files_only": True}
    if "tokenizerSource" in checkpoint:
        original = Path(checkpoint["tokenizerSource"])
        tokenizer_options["fix_mistral_regex"] = False
    else:
        original = Path(checkpoint["assets"]) / "model"
    tokenizer = load_tokenizer(model, tokenizer_options, eos)
    original_tokenizer = load_tokenizer(original, tokenizer_options, eos)
    checks = token_check(output, tokenizer, original_tokenizer)
    constraint_vocab = grammar_tokenizer(tokenizer._tokenizer, model, tokenizer.eos_token_ids)
    cases = evaluation_cases(output)
    if expanded_run(output):
        cases += evaluation_cases(output, final=True)
    for index, case in enumerate(cases):
        prompt = generation_prompt(tokenizer, case["messages"])
        if prompt != generation_prompt(original_tokenizer, case["messages"]) or len(prompt) + MAX_REPLY > MAX_SEQUENCE:
            raise ValueError(f"Generation prefix changed or exceeds the budget for {case['id']}.")
        sample = {"answer": "Example.\n```python\nprint(3)\n```", "decision": case["expectedDecision"],
                  "sourceIds": case["guideIds"], "steps": ["Check the record."]}
        schema = case_grammar(case["guideIds"])
        valid = retrieval.encode(sample)
        valid_ids = tokenizer.encode(valid, add_special_tokens=False)
        matcher = LLMatcher(constraint_vocab, schema, log_level=0)
        if not matcher.consume_tokens(valid_ids) or not matcher.is_accepting():
            raise ValueError(f"The decoding grammar cannot complete a valid answer for {case['id']}: {matcher.get_error()}")
        invalid = [f"```json\n{valid}\n```", retrieval.encode({**sample, "decision": "use"}),
                   retrieval.encode({**sample, "sourceIds": ["unknown.guide"]}),
                   retrieval.encode({**sample, "extra": "field"}), retrieval.encode({**sample, "answer": " "}),
                   retrieval.encode({**sample, "steps": ["Check"] * 5})]
        for text in invalid:
            matcher = LLMatcher(constraint_vocab, schema, log_level=0)
            if matcher.consume_tokens(tokenizer.encode(text, add_special_tokens=False)) and matcher.is_accepting():
                raise ValueError(f"The decoding grammar accepted an invalid answer for {case['id']}: {text}")
        if index == 0:
            check_decoder(constraint_vocab, schema, tokenizer, valid_ids, valid)
    write_once(output / "token-check.json", {"splits": checks, "testCasesChecked": len(cases),
                                            "dataset": bench.read_json(output / "dataset.json"), "checkpoint": checkpoint})
    print(f"Verified all {sum(split['validated'] for split in checks.values())} training and validation masks, "
          f"and the decoding contract for {len(cases)} evaluation cases. No model weights were loaded.")


def check_decoder(grammar_tokens, grammar, tokenizer, reply_tokens, expected):
    import mlx.core as mx

    process = constrained_logits(grammar_tokens, grammar)
    eos = grammar_tokens.eos_token
    if eos not in tokenizer.eos_token_ids:
        raise ValueError("The decoder and MLX have different end-of-sequence tokens.")
    fence = tokenizer.encode("```json", add_special_tokens=False)[0]
    generated = [tokenizer.bos_token_id]
    detokenizer = tokenizer.detokenizer
    detokenizer.reset()
    with mx.stream(mx.cpu):
        for expected_id in [*reply_tokens, eos, eos]:
            logits = mx.zeros((1, grammar_tokens.vocab_size), dtype=mx.bfloat16)
            logits[0, expected_id] = 1
            if len(generated) == 1:
                logits[0, fence] = 2
                logits[0, eos] = 3
            selected = mx.argmax(process(mx.array(generated), logits), axis=-1).item()
            if selected != expected_id:
                raise ValueError(f"Decoder preflight expected token {expected_id}, received {selected}.")
            if selected != eos:
                detokenizer.add_token(selected)
            generated.append(selected)
    detokenizer.finalize()
    if detokenizer.text.strip() != expected or retrieval.parse_reply(detokenizer.text) is None:
        raise ValueError("MLX streaming detokenization changed a schema-conforming reply.")


def evaluate(output, stage, *, completion=None):
    import mlx.core as mx
    from mlx_lm import load, stream_generate
    from mlx_lm.sample_utils import make_sampler

    folder = output / stage
    if stage == "adapted":
        completion = bench.read_json(output / "training-complete.json")
    final = stage.startswith("final/")
    if final:
        selection = bench.read_json(output / "final/selected-checkpoint.json")
        if stage == "final/adapted" and completion != selection:
            raise ValueError("The holdout adapter must match the recorded checkpoint selection.")
    adapter = Path(completion["adapter"]) if completion else None
    if adapter:
        if bench.file_digest(adapter / "adapters.safetensors") != completion["sha256"]:
            raise ValueError("The trained adapter has changed.")
        config_hash = completion.get("adapterConfigSha256")
        if config_hash and bench.file_digest(adapter / "adapter_config.json") != config_hash:
            raise ValueError("The saved adapter configuration has changed.")
    cases = evaluation_cases(output, final=final)
    identity = {"dataset": bench.read_json(output / "dataset.json"), "checkpoint": bench.read_json(output / "checkpoint.json"),
                "adapter": str(adapter) if adapter else None,
                "adapterSha256": completion["sha256"] if adapter else None}
    if completion and "adapterConfigSha256" in completion:
        identity["adapterConfigSha256"] = completion["adapterConfigSha256"]
    if expanded_run(output):
        identity["caseSet"] = "final" if final else "diagnostic"
    write_once(folder / "inputs.json", identity)
    saved = folder / "answers"
    pending = [case for case in cases if not (saved / f"{case['id']}.json").exists()]
    if pending:
        mx.random.seed(SEED)
        started = perf_counter()
        model, tokenizer = load(str(output / "model"), adapter_path=str(adapter) if adapter else None,
                                tokenizer_config={"trust_remote_code": False})
        print(f"Loaded {stage} model in {perf_counter() - started:.1f} seconds.")
        constraint_vocab = grammar_tokenizer(tokenizer._tokenizer, output / "model", tokenizer.eos_token_ids)
        sampler = make_sampler(temp=0.0)
        for case in pending:
            tokens = generation_prompt(tokenizer, case["messages"])
            if len(tokens) + MAX_REPLY > MAX_SEQUENCE:
                raise ValueError(f"{case['id']} exceeds the shared token budget")
            mx.reset_peak_memory()
            first_text_ms = None
            parts = []
            response = None
            started = perf_counter()
            processor = constrained_logits(constraint_vocab, case_grammar(case["guideIds"]))
            for response in stream_generate(model, tokenizer, tokens, max_tokens=MAX_REPLY, sampler=sampler,
                                            logits_processors=[processor]):
                if response.text and first_text_ms is None:
                    first_text_ms = (perf_counter() - started) * 1000
                parts.append(response.text)
            if response is None or response.finish_reason is None:
                raise RuntimeError(f"Generation ended without a final response for {case['id']}.")
            elapsed_ms = (perf_counter() - started) * 1000
            raw = "".join(parts)
            parsed = retrieval.parse_reply(raw)
            bench.write_json(saved / f"{case['id']}.json", {
                "id": case["id"], "raw": raw, "parsed": parsed,
                "decisionMatches": bool(parsed and parsed["decision"] == case["expectedDecision"]),
                "citationsInContext": bool(parsed and set(parsed["sourceIds"]) <= set(case["guideIds"])),
                "elapsedMs": round(elapsed_ms, 3), "firstTextMs": first_text_ms,
                "promptTokens": len(tokens), "outputTokens": response.generation_tokens,
                "finishReason": response.finish_reason, "mlxPeakBytes": mx.get_peak_memory(),
            })
            print(f"{stage}: saved {case['id']}", flush=True)
    replies = [bench.read_json(saved / f"{case['id']}.json") for case in cases]
    bench.write_json(folder / "summary.json", {
        "replies": len(replies), "validFormat": sum(r["parsed"] is not None for r in replies),
        "correctDecision": sum(r["decisionMatches"] for r in replies),
        "citationsInContext": sum(r["citationsInContext"] for r in replies),
        "medianReplyMs": statistics.median(r["elapsedMs"] for r in replies),
        "lengthLimited": sum(r["finishReason"] == "length" for r in replies),
        "mlxPeakBytes": max(r["mlxPeakBytes"] for r in replies),
    }, replace=True)


def offline_call(output, python, args, log, *, measure=False):
    timing = ["/usr/bin/time", "-l"] if measure else []
    env = settings(output, offline=True)
    env["PYTHONPATH"] = str(output / "decoder")
    run_logged([SANDBOX, "-p", OFFLINE, *timing, str(python), *args], log, env)


def train(output, python, *, smoke):
    stage = "smoke" if smoke else "training"
    marker = output / f"{stage}-complete.json"
    if marker.exists():
        print(f"{stage} is complete. See {marker}.")
        return
    verification = bench.read_json(output / "token-check.json")
    if verification["dataset"] != bench.read_json(output / "dataset.json") or verification["checkpoint"] != bench.read_json(output / "checkpoint.json"):
        raise ValueError("Run preflight against the current dataset and checkpoint before training.")
    if bench.read_json(output / "baseline/summary.json")["replies"] != TEST_COUNT:
        raise ValueError("Finish the base-model comparison before training.")
    if not smoke:
        bench.read_json(output / "smoke-complete.json")
    parent = output / stage
    parent.mkdir(exist_ok=True)
    folder = Path(mkdtemp(prefix="attempt-", dir=parent))
    data = output / ("smoke-data" if smoke else "data")
    expanded = expanded_run(output)
    iters = 2 if smoke else EXPANDED_ITERATIONS[-1] if expanded else 80
    config = {
        "model": str(output / "model"), "data": str(data), "train": True, "fine_tune_type": "lora",
        "mask_prompt": True, "num_layers": 4, "batch_size": 1, "grad_accumulation_steps": 2,
        "max_seq_length": MAX_SEQUENCE, "grad_checkpoint": True, "iters": iters,
        "learning_rate": 1e-5, "seed": SEED, "steps_per_report": 1 if smoke else 10 if expanded else 5,
        "steps_per_eval": 2 if smoke else 50 if expanded else 20, "val_batches": 1 if smoke else -1,
        "save_every": 2 if smoke else 100 if expanded else 20, "adapter_path": str(folder / "adapter"),
        "lora_parameters": {"rank": 8, "scale": 16.0, "dropout": 0.0,
                            "keys": ["self_attn.q_proj", "self_attn.o_proj"]},
    }
    options = folder / "config.json"
    bench.write_json(options, config)
    swap_before = subprocess.check_output(["/usr/sbin/sysctl", "-n", "vm.swapusage"], text=True).strip()
    started = perf_counter()
    offline_call(output, python, ["-m", "mlx_lm", "lora", "--config", str(options)], folder / "training.log", measure=True)
    elapsed = perf_counter() - started
    adapter = folder / "adapter/adapters.safetensors"
    write_once(marker, {"adapter": str(adapter.parent), "sha256": bench.file_digest(adapter),
                        "elapsedSeconds": round(elapsed, 2), "iterations": iters,
                        "adapterBytes": adapter.stat().st_size, "swapBefore": swap_before,
                        "swapAfter": subprocess.check_output(["/usr/sbin/sysctl", "-n", "vm.swapusage"], text=True).strip()})
    print(f"{stage} finished. Adapter: {adapter}")


def blind_review(output, variants, destination, *, final=False):
    cases = evaluation_cases(output, final=final)
    randomizer = random.Random(SEED + 1)
    examples, key = [], {}
    for case in cases:
        order = list(variants)
        randomizer.shuffle(order)
        labels = {chr(ord("A") + i): variant for i, variant in enumerate(order)}
        visible = {label: bench.read_json(output / variant / "answers" / f"{case['id']}.json")["raw"]
                   for label, variant in labels.items()}
        examples.append({**case, "replies": visible, "checks": dict.fromkeys(labels)})
        key[case["id"]] = labels
    write_once(destination / "blind-review.json", examples)
    write_once(destination / "blind-review-key.json", key)
    print(f"Saved blind review checklist in {destination}")


def checkpoint_stage(iteration):
    return f"checkpoints/iter-{iteration:03d}"


def adapter_layout(path):
    with path.open("rb") as handle:
        size = int.from_bytes(handle.read(8), "little")
        if not 0 < size <= 1_048_576:
            raise ValueError(f"Invalid adapter header size in {path}")
        header = json.loads(handle.read(size))
    return {name: (value["dtype"], value["shape"]) for name, value in header.items() if name != "__metadata__"}


def prepare_checkpoints(output):
    expanded = expanded_run(output)
    iterations = EXPANDED_ITERATIONS if expanded else EARLY_ITERATIONS
    final_iteration = EXPANDED_ITERATIONS[-1] if expanded else 80
    training = bench.read_json(output / "training-complete.json")
    original = Path(training["adapter"])
    final = original / "adapters.safetensors"
    config = original / "adapter_config.json"
    if training["iterations"] != final_iteration or bench.file_digest(final) != training["sha256"]:
        raise ValueError(f"The completed {final_iteration}-iteration adapter does not match this trial.")
    adapter_config = bench.read_json(config)
    if adapter_config["model"] != str(output / "model") or adapter_config["iters"] != final_iteration:
        raise ValueError("The adapter configuration points to a different training run.")

    controls = {"dataset": bench.read_json(output / "dataset.json"), "checkpoint": bench.read_json(output / "checkpoint.json")}
    checks = {"baseline": (None, None)}
    if expanded:
        controls["caseSet"] = "diagnostic"
    else:
        checks["adapted"] = (str(original), training["sha256"])
    for stage, (adapter, sha) in checks.items():
        identity = bench.read_json(output / stage / "inputs.json")
        if identity != {**controls, "adapter": adapter, "adapterSha256": sha}:
            raise ValueError(f"Saved {stage} replies belong to a different trial.")
        if bench.read_json(output / stage / "summary.json")["replies"] != TEST_COUNT:
            raise ValueError(f"Finish the {stage} evaluation before comparing checkpoints.")

    layout = adapter_layout(final)
    config_hash = bench.file_digest(config)
    weights = {}
    known_hashes = set()
    for iteration in iterations:
        source = original / f"{iteration:07d}_adapters.safetensors"
        if not source.is_file() or adapter_layout(source) != layout:
            raise ValueError(f"Missing or incompatible adapter checkpoint: {source}")
        sha = bench.file_digest(source)
        if (sha == training["sha256"]) != (iteration == final_iteration):
            raise ValueError(f"Checkpoint {iteration} disagrees with the final adapter provenance.")
        if sha in known_hashes:
            raise ValueError(f"Checkpoint {iteration} duplicates another saved adapter.")
        known_hashes.add(sha)
        weights[iteration] = (source, sha)

    for iteration, (source, sha) in weights.items():
        folder = output / checkpoint_stage(iteration)
        adapter = folder / "adapter"
        adapter.mkdir(parents=True, exist_ok=True)
        for name, target in (("adapters.safetensors", source), ("adapter_config.json", config)):
            link = adapter / name
            if not link.exists() and not link.is_symlink():
                link.symlink_to(target)
            elif not link.is_symlink() or link.resolve() != target.resolve():
                raise ValueError(f"Checkpoint link has changed: {link}")
        write_once(folder / "saved-checkpoint.json", {"iteration": iteration, "adapter": str(adapter),
                                                      "sha256": sha, "adapterConfigSha256": config_hash})


def checkpoint_scorecard(output, variants, destination, *, final=False):
    cases = evaluation_cases(output, final=final)
    comparisons = []
    for stage, iteration in variants.items():
        folder = output / stage
        summary = bench.read_json(folder / "summary.json")
        replies = [bench.read_json(folder / "answers" / f"{case['id']}.json") for case in cases]
        by_mode = {mode: {"correct": 0, "cases": 0} for mode in retrieval.MODES}
        for case, reply in zip(cases, replies):
            mode = by_mode[case["expectedDecision"]]
            mode["cases"] += 1
            mode["correct"] += reply["decisionMatches"]
        first_text = [reply["firstTextMs"] for reply in replies if reply["firstTextMs"] is not None]
        comparisons.append({"iteration": iteration, "stage": stage, **summary, "decisionByMode": by_mode,
                            "medianFirstTextMs": statistics.median(first_text) if first_text else None,
                            "medianOutputTokens": statistics.median(reply["outputTokens"] for reply in replies)})
    purpose = "final-holdout" if final else "checkpoint-selection-diagnostic"
    bench.write_json(destination / "scorecard.json", {"purpose": purpose, "variants": comparisons}, replace=True)


def run_checkpoints(output, python, script):
    prepare_checkpoints(output)
    expanded = expanded_run(output)
    variants = {"baseline": None}
    for iteration in (EXPANDED_ITERATIONS if expanded else EARLY_ITERATIONS):
        stage = checkpoint_stage(iteration)
        print(f"Evaluating the saved {iteration}-iteration adapter on {TEST_COUNT} cases.", flush=True)
        call = [script, "_evaluate", "--output", str(output), "--checkpoint-iteration", str(iteration)]
        offline_call(output, python, call, output / stage / "evaluation.log")
        variants[stage] = iteration
    if not expanded:
        variants["adapted"] = 80
    checkpoint_scorecard(output, variants, output / "checkpoints")
    blind_review(output, variants, output / "checkpoints")


def confirm_checkpoint(output, python, script, iteration):
    prepare_checkpoints(output)
    diagnostic = bench.read_json(output / "checkpoints/scorecard.json")
    if not any(row["iteration"] == iteration and row["replies"] == TEST_COUNT for row in diagnostic["variants"]):
        raise ValueError("Finish scoring the diagnostic checkpoints before opening the final holdout.")
    completion = bench.read_json(output / checkpoint_stage(iteration) / "saved-checkpoint.json")
    write_once(output / "final/selected-checkpoint.json", completion)
    variants = {"final/baseline": None, "final/adapted": iteration}
    for stage in variants:
        call = [script, "_evaluate", "--output", str(output), "--variant", stage]
        offline_call(output, python, call, output / stage / "evaluation.log")
    checkpoint_scorecard(output, variants, output / "final", final=True)
    blind_review(output, variants, output / "final", final=True)


def main(model_key):
    ministral = model_key == "ministral"
    parser = argparse.ArgumentParser(description=__doc__)
    stages = ["check", "preflight", "baseline", "smoke", "train", "adapted", "_verify", "_evaluate"]
    if ministral:
        stages.extend(("checkpoints", "final"))
    parser.add_argument("stage", choices=stages)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--assets", type=Path, default=DEFAULT_ASSETS, help="Completed Gemma run supplying the shared MLX environment and training data.")
    parser.add_argument("--decoder-wheel", type=Path, help="Use a local copy of the pinned LLGuidance wheel.")
    parser.add_argument("--variant", choices=["baseline", "adapted", "final/baseline", "final/adapted"], help=argparse.SUPPRESS)
    parser.add_argument("--checkpoint-iteration", type=int, choices=EARLY_ITERATIONS + EXPANDED_ITERATIONS, help=argparse.SUPPRESS)
    if ministral:
        parser.add_argument("--expanded", action="store_true", help="Use the balanced dataset and 500-iteration schedule.")
        parser.add_argument("--select-iteration", type=int, choices=EXPANDED_ITERATIONS,
                            help="Lock the chosen checkpoint before running the final holdout.")
    args = parser.parse_args()
    expanded = ministral and args.expanded
    default = (EXPANDED_RUN if expanded else MINISTRAL_RUN) if ministral else DEFAULT_RUN
    output = (args.output or default).resolve()
    if args.stage == "check":
        _, manifest = assemble(model_key, expanded=expanded)
        print(f"Verified dataset: {manifest['counts']}. Run directory: {output}")
        return
    if args.stage == "_verify":
        preflight(output)
        return
    if args.stage == "_evaluate":
        if ministral and args.checkpoint_iteration is not None and args.variant is None:
            stage = checkpoint_stage(args.checkpoint_iteration)
            evaluate(output, stage, completion=bench.read_json(output / stage / "saved-checkpoint.json"))
        elif args.variant is not None and args.checkpoint_iteration is None:
            completion = bench.read_json(output / "final/selected-checkpoint.json") if args.variant == "final/adapted" else None
            evaluate(output, args.variant, completion=completion)
        else:
            parser.error("Evaluation requires exactly one supported variant or checkpoint.")
        return
    if args.stage == "final" and (not expanded or args.select_iteration is None):
        parser.error("The final holdout requires --expanded and --select-iteration.")
    if expanded and args.stage == "adapted":
        parser.error("Use checkpoints to compare expanded adapters on the diagnostic cases, then final for the holdout.")
    if platform.system() != "Darwin" or platform.machine() != "arm64" or not Path(SANDBOX).is_file():
        raise RuntimeError("This local trial requires Apple Silicon macOS and sandbox-exec.")
    assets = args.assets.resolve()
    python = assets / "venv/bin/python"
    if output == assets:
        raise ValueError("Choose a separate directory for the corrected trial.")
    if not python.is_file():
        raise ValueError(f"The completed Gemma trial's Python environment is missing: {python}")
    output.mkdir(parents=True, exist_ok=True)
    with (output / "run.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError(f"A trial phase is already running in {output}") from error
        prepare(output, model_key, expanded=expanded)
        if not expanded:
            for split in ("train", "valid"):
                if (output / "data" / f"{split}.jsonl").read_bytes() != (assets / "data" / f"{split}.jsonl").read_bytes():
                    raise ValueError(f"The {split} rows differ from the completed Gemma trial.")
        provisioning = args.stage in ("preflight", "baseline")
        if ministral:
            gemma_tests = DEFAULT_RUN / "test-cases.jsonl"
            if not expanded and gemma_tests.is_file() and gemma_tests.read_bytes() != (output / "test-cases.jsonl").read_bytes():
                raise ValueError("The evaluation prompts differ from the paired Gemma trial.")
            prepare_ministral(output, python, allow_download=provisioning, reuse=MINISTRAL_RUN if expanded else None)
        else:
            prepare_model(output, assets)
        script = str(Path(sys.argv[0]).resolve())
        if provisioning:
            install_decoder(output, python, args.decoder_wheel)
            offline_call(output, python, [script, "_verify", "--output", str(output)], output / "preflight.log")
        if ministral and args.stage != "preflight":
            verify_ministral_weights(output, python, allow_download=args.stage == "baseline")
        if args.stage in ("smoke", "train"):
            train(output, python, smoke=args.stage == "smoke")
        elif args.stage == "checkpoints":
            run_checkpoints(output, python, script)
        elif args.stage == "final":
            confirm_checkpoint(output, python, script, args.select_iteration)
        elif args.stage in ("baseline", "adapted"):
            call = [script, "_evaluate", "--output", str(output), "--variant", args.stage]
            offline_call(output, python, call, output / f"{args.stage}.log")
            if args.stage == "adapted":
                blind_review(output, ("baseline", "adapted"), output)
        print(f"Saved trial files in {output}")


def cli(model_key):
    try:
        main(model_key)
    except KeyboardInterrupt:
        print("\nPaused. Evaluation keeps saved replies. An interrupted training run stays in its own attempt directory.", file=sys.stderr)
        sys.exit(130)
    except (KeyError, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        print(f"{model_key.capitalize()} trial: {error}", file=sys.stderr)
        sys.exit(1)
