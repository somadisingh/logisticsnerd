"""Prepare and check the local workflow harness without invoking a model."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from local_ai_qlora import EXPANDED_SYSTEM, SYSTEM
from local_ai_retrieval import encode, parse_reply
from local_ai_workflow_facts import FACT_VERSION, normalize_facts
from local_ai_workflow_guard import review_reply


BUNDLE = Path(__file__).resolve().parents[1] / "docs/standalone/local-ai"
SUITE = BUNDLE / "ministral-development-v2.json"
SUITE_SHA256 = "a94b8cba911351dd1b3e9cd38f48951ec50fa69b75af0621fba8aebdc2c353cf"
RUBRIC = BUNDLE / "ministral-development-rubric.md"
RUBRIC_SHA256 = "728ab44678db690b75a3e03bf67427174337d6c86e6cd85067946484b9312d42"


def read_pinned(path, digest):
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != digest:
        raise ValueError(f"The audited file has changed: {path}")
    return content


def load_fixtures():
    suite = json.loads(read_pinned(SUITE, SUITE_SHA256))
    read_pinned(RUBRIC, RUBRIC_SHA256)
    if suite["split"] != "development":
        raise ValueError("This harness accepts only the development suite")
    book = json.loads(read_pinned(BUNDLE / "knowledge.json", suite["knowledgeSha256"]))
    if book["releaseId"] != suite["releaseId"]:
        raise ValueError("The suite and guide release differ")
    return suite, {article["id"]: article for article in book["articles"]}


def normalized(case):
    try:
        return normalize_facts(case["verifiedFacts"])
    except ValueError as error:
        raise ValueError(f"{case['id']}: {error}") from error


def prepare_inputs(suite, articles, prompt, fact_format):
    system = SYSTEM if prompt == "original" else EXPANDED_SYSTEM
    for case in suite["cases"]:
        facts = normalized(case) if fact_format == "normalized" else case["verifiedFacts"]
        guides = [articles[key] for key in case["suppliedGuideIds"]]
        public = {"screen": case["screen"], "question": case["question"], "verifiedFacts": facts,
                  "guides": [{field: guide[field] for field in ("id", "steps", "constraints")} for guide in guides]}
        row = {"caseId": case["id"], "suiteId": suite["suiteId"], "suiteSha256": SUITE_SHA256,
               "promptVersion": prompt, "factVersion": FACT_VERSION if fact_format == "normalized" else "fixture-original",
               "messages": [{"role": "system", "content": system}, {"role": "user", "content": encode(public)}]}
        yield {**row, "inputSha256": hashlib.sha256(encode(row).encode()).hexdigest()}


def load_raw(path, inputs):
    raw = {}
    with path.open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, start=1):
            row = json.loads(line)
            if not isinstance(row, dict) or row.keys() != {"caseId", "inputSha256", "raw"}:
                raise ValueError(f"Expected caseId, inputSha256 and raw at line {number}")
            case_id = row["caseId"]
            if not isinstance(case_id, str) or case_id not in inputs or case_id in raw or not isinstance(row["raw"], str):
                raise ValueError(f"Invalid, duplicate or unrecognized case at line {number}")
            if row["inputSha256"] != inputs[case_id]["inputSha256"]:
                raise ValueError(f"Prompt or facts do not match the recorded input for {case_id}")
            raw[case_id] = row["raw"]
    if raw.keys() != inputs.keys():
        raise ValueError("The raw file must contain exactly one reply for each development case")
    return raw


def render_outputs(suite, inputs, raw):
    for case in suite["cases"]:
        result = review_reply(case["screen"], case["question"], normalized(case), case["suppliedGuideIds"], raw[case["id"]])
        identity = {key: inputs[case["id"]][key] for key in ("caseId", "suiteId", "suiteSha256", "inputSha256", "promptVersion", "factVersion")}
        yield {**identity, "guardFactVersion": FACT_VERSION, **result}


def check(suite):
    outcomes = Counter()
    for case in suite["cases"]:
        rubric = case["rubric"]
        result = review_reply(case["screen"], case["question"], normalized(case), case["suppliedGuideIds"], None)
        rendered = result["rendered"]
        if (parse_reply(encode(rendered)) != rendered or rendered["decision"] != rubric["decision"] or
                not set(rubric["requiredSourceIds"]) <= set(rendered["sourceIds"]) <= set(case["suppliedGuideIds"])):
            raise ValueError(f"The deterministic result disagrees with the audited route or guide contract: {case['id']}")
        outcomes[rendered["decision"]] += 1
    print(f"Validated {sum(outcomes.values())} development fixtures with {FACT_VERSION}: {dict(sorted(outcomes.items()))}")


def write_jsonl(rows, destination):
    if destination is None:
        for row in rows:
            print(encode(row))
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=destination.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            for row in rows:
                handle.write(encode(row) + "\n")
            handle.close()
            destination.hardlink_to(temporary)
        finally:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stages = parser.add_subparsers(dest="stage", required=True)
    stages.add_parser("check")
    prepare = stages.add_parser("prepare")
    prepare.add_argument("--prompt", choices=("original", "expanded"), default="expanded")
    prepare.add_argument("--facts", choices=("original", "normalized"), default="normalized")
    prepare.add_argument("--output", type=Path)
    render = stages.add_parser("render")
    render.add_argument("--raw-file", type=Path, required=True)
    render.add_argument("--prompt", choices=("original", "expanded"), default="expanded")
    render.add_argument("--facts", choices=("original", "normalized"), default="normalized")
    render.add_argument("--output", type=Path)
    args = parser.parse_args()
    suite, articles = load_fixtures()
    if args.stage == "check":
        check(suite)
    elif args.stage == "prepare":
        write_jsonl(prepare_inputs(suite, articles, args.prompt, args.facts), args.output)
    else:
        if args.output and args.output.resolve() == args.raw_file.resolve():
            raise ValueError("Choose a separate location for the raw and rendered records")
        inputs = {row["caseId"]: row for row in prepare_inputs(suite, articles, args.prompt, args.facts)}
        raw = load_raw(args.raw_file, inputs)
        write_jsonl(render_outputs(suite, inputs, raw), args.output)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError) as error:
        print(f"Workflow development harness: {error}", file=sys.stderr)
        sys.exit(1)
