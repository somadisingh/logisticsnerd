"""Prepare, run, and review the standalone LogisticsNerd retrieval benchmark."""

import argparse
from collections import defaultdict
import ipaddress
import json
import os
from pathlib import Path
import statistics
import sys
from tempfile import NamedTemporaryFile
from time import perf_counter
import urllib.error
import urllib.parse
import urllib.request

import local_ai_retrieval as retrieval


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "docs/standalone/local-ai"
DEFAULT_URL = "http://127.0.0.1:11437"
EMBED_DIGEST = "e84a7acc23943b7a589852cf6da122f0b925631b7884f297a001303dff54ffe6"
OPTIONS = {"num_ctx": retrieval.CONTEXT_TOKENS, "num_predict": retrieval.OUTPUT_TOKENS,
           "temperature": 0, "top_p": 1, "seed": 41}
CONFIGS = {item.id: item for item in retrieval.CONFIGURATIONS}


def file_digest(path):
    return retrieval.digest(path.read_bytes())


def harness_digest():
    sources = [Path(__file__), Path(retrieval.__file__)]
    return retrieval.digest(b"\0".join(path.read_bytes() for path in sources))


def read_json(path):
    return json.loads(path.read_bytes())


def write_json(path, data, *, replace=False):
    if path.exists() and not replace:
        raise FileExistsError(f"{path} already exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            handle.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def select(all_items, requested):
    if not requested:
        return list(all_items)
    missing = set(requested) - set(all_items)
    if missing:
        raise ValueError("Unknown selection: " + ", ".join(sorted(missing)))
    return list(dict.fromkeys(requested))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Ollama:
    def __init__(self, url):
        parsed = urllib.parse.urlsplit(url)
        if (parsed.scheme != "http" or parsed.path not in ("", "/") or parsed.query or parsed.fragment
                or parsed.username is not None or not parsed.hostname
                or not ipaddress.ip_address(parsed.hostname).is_loopback):
            raise ValueError("Use a numeric HTTP loopback address for the local Ollama endpoint")
        self.url = url.rstrip("/")
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        self.version = self.call("/api/version")["version"]
        self.tags = {row["name"]: row["digest"] for row in self.call("/api/tags")["models"]}

    def call(self, path, body=None):
        data = None if body is None else retrieval.encode(body).encode()
        request = urllib.request.Request(self.url + path, data=data, headers={"Content-Type": "application/json"})
        try:
            with self.opener.open(request, timeout=180) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            details = error.read(600).decode(errors="replace")
            raise RuntimeError(f"{path}: HTTP {error.code} {details}") from error
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            raise RuntimeError(f"{path}: {error}") from error

    def verify(self, name, digest):
        actual = self.tags.get(name, "")
        if not actual.startswith(digest):
            raise ValueError(f"Cached model {name} does not match the pinned artifact {digest}")
        return actual

    def running(self):
        return self.call("/api/ps")["models"]

    def require_idle(self):
        running = self.running()
        if running:
            raise RuntimeError("Use an idle benchmark runtime. Loaded models: "
                               + ", ".join(row["name"] for row in running))

    def embed(self, inputs):
        result = self.call("/api/embed", {
            "model": retrieval.EMBED_MODEL, "input": inputs, "truncate": False, "keep_alive": "6m",
        })
        return result["embeddings"]

    def unload(self, name):
        if any(row["name"] == name for row in self.running()):
            self.call("/api/generate", {"model": name, "keep_alive": 0, "stream": False})

    def chat(self, model, messages):
        started = perf_counter()
        reply = self.call("/api/chat", {
            "model": model, "messages": messages, "format": retrieval.RESPONSE_SCHEMA,
            "think": retrieval.MODELS[model][1], "options": OPTIONS, "keep_alive": "6m", "stream": False,
        })
        return reply, round((perf_counter() - started) * 1000, 3)


def prepare(args):
    bundle = retrieval.load_bundle(args.bundle, args.split)
    wanted_configs = select(CONFIGS, args.config)
    cases = {case["id"]: case for case in bundle["cases"]}
    case_ids = select(cases, args.case)
    use_embed = any(CONFIGS[name].search in ("semantic", "hybrid") for name in wanted_configs)
    client = Ollama(args.url) if use_embed else None
    if client:
        client.require_idle()
    embed_config = None if not client else {
        "model": retrieval.EMBED_MODEL, "digest": client.verify(retrieval.EMBED_MODEL, EMBED_DIGEST),
        "runtimeVersion": client.version,
    }
    plan = {
        "formatVersion": 1, "harnessSha256": harness_digest(), "bundleSha256": bundle["manifestSha256"],
        "releaseId": bundle["releaseId"], "bundleBytes": bundle["bundleBytes"], "split": args.split,
        "models": {model: settings[0] for model, settings in retrieval.MODELS.items()},
        "configurations": wanted_configs, "caseIds": case_ids, "options": OPTIONS, "embedding": embed_config,
        "documentIndexMs": 0, "baselines": [], "jobs": [],
    }
    index_options = (bundle["releaseId"], bundle["articles"], client.embed if client else None)
    indexes = {}
    try:
        for case_id in case_ids:
            case = cases[case_id]
            experiment = retrieval.public_case(case)
            overlays = tuple(case.get("overlays", []))
            if overlays not in indexes:
                started = perf_counter()
                candidates = list(index_options[1])
                for overlay_id in overlays:
                    overlay = bundle["overlays"][overlay_id]
                    candidates.append({**overlay["article"], "releaseId": overlay["releaseId"]})
                index = retrieval.GuideIndex(index_options[0], candidates, index_options[2])
                indexes[overlays] = index
                if client:
                    index.prepare_semantic()
                plan["documentIndexMs"] += (perf_counter() - started) * 1000
            index = indexes[overlays]
            direct = index.retrieve(experiment, CONFIGS["direct"])
            plan["baselines"].append({
                "caseId": case_id, "articleIds": direct["articleIds"], "path": direct["path"],
                "snapshot": experiment["snapshot"],
                "guides": [index.articles[article] for article in direct["articleIds"]],
            })
            for name in wanted_configs:
                trace = direct if name == "direct" else index.retrieve(experiment, CONFIGS[name])
                messages, included = retrieval.messages_for(experiment, trace["articleIds"], index.articles)
                trace = {**trace, "promptArticleIds": included}
                plan["jobs"].append({
                    "caseId": case_id, "configuration": name, "retrieval": trace, "messages": messages,
                })
    finally:
        for index in indexes.values():
            index.close()
        if client:
            client.unload(retrieval.EMBED_MODEL)
    plan["documentIndexMs"] = round(plan["documentIndexMs"], 3)
    write_json(args.output, plan)
    print(f"Prepared {len(plan['jobs'])} retrieval jobs for {len(plan['models'])} models at {args.output}")


def result_key(model, job):
    return retrieval.digest(retrieval.encode([model, job["configuration"], job["caseId"]]).encode())[:24]


def plan_in(args, *, check_harness=False):
    plan = read_json(args.plan)
    bundle = retrieval.load_bundle(args.bundle, plan["split"])
    if (plan["formatVersion"] != 1 or plan["bundleSha256"] != bundle["manifestSha256"]
            or plan["releaseId"] != bundle["releaseId"]):
        raise ValueError("Plan and knowledge bundle versions do not match")
    if check_harness and plan["harnessSha256"] != harness_digest():
        raise ValueError("Harness changed after preparation. Prepare a new plan and results directory.")
    return plan, bundle


def run(args):
    plan, _ = plan_in(args, check_harness=True)
    models = select(plan["models"], args.model)
    client = Ollama(args.url)
    for model in models:
        client.verify(model, retrieval.MODELS[model][0])
    client.require_idle()
    metadata = {
        "planSha256": file_digest(args.plan), "runtimeVersion": client.version, "options": plan["options"],
        "modelDigests": plan["models"],
    }
    metadata_path = args.results / "run.json"
    if metadata_path.exists():
        if read_json(metadata_path) != metadata:
            raise ValueError("This result directory belongs to a different plan or Ollama version")
    else:
        write_json(metadata_path, metadata)
    incomplete = False
    for model in models:
        memory = None
        count = 0
        try:
            for job in plan["jobs"]:
                key = result_key(model, job)
                path = args.results / "answers" / f"{key}.json"
                previous = read_json(path) if path.exists() else None
                if previous and (previous["status"] == "complete" or not args.retry_errors):
                    incomplete |= previous["status"] != "complete"
                    continue
                row = {"key": key, "model": model, "configuration": job["configuration"], "caseId": job["caseId"],
                       "attempt": previous["attempt"] + 1 if previous else 1}
                try:
                    reply, elapsed = client.chat(model, job["messages"])
                    raw = reply["message"].get("content", "")
                    parsed = retrieval.parse_reply(raw)
                    if memory is None:
                        model_state = next((value for value in client.running() if value["name"] == model), {})
                        memory = {field: model_state.get(field) for field in ("runner", "size", "size_vram", "context_length")}
                    row.update(
                        status="complete", raw=raw, parsed=parsed, elapsedMs=elapsed, modelMemory=memory,
                        generation={field: reply.get(field) for field in (
                            "done_reason", "load_duration", "prompt_eval_count", "prompt_eval_cached_count", "eval_count",
                        )},
                    )
                except RuntimeError as error:
                    row.update(status="error", error=str(error))
                    incomplete = True
                write_json(path, row, replace=True)
                count += 1
                if row["status"] == "error":
                    print(f"{model}: {row['error']} — remaining jobs can be resumed.", file=sys.stderr, flush=True)
                    break
                if count % 10 == 0:
                    print(f"{model}: recorded {count} new replies", flush=True)
        finally:
            client.unload(model)
        print(f"{model}: {count} records written in {args.results}", flush=True)
    return 2 if incomplete else 0


def average(values):
    return round(statistics.mean(values), 4) if values else None


def report(args):
    plan, bundle = plan_in(args)
    metadata_path = args.results / "run.json"
    has_results = metadata_path.exists()
    if has_results and read_json(metadata_path)["planSha256"] != file_digest(args.plan):
        raise ValueError("The result directory belongs to a different preparation plan")
    reviews = {} if args.reviews is None else {row["key"]: row for row in read_json(args.reviews)}
    expected = {case["id"]: case["expected"] for case in bundle["cases"]}
    source_scores = defaultdict(list)
    for job in plan["jobs"]:
        required = set(expected[job["caseId"]]["requiredSources"])
        shown = set(job["retrieval"]["promptArticleIds"])
        source_scores[job["configuration"]].append(len(required & shown) / len(required))
    groups = defaultdict(list)
    review_queue = []
    for model in plan["models"]:
        for job in plan["jobs"]:
            key = result_key(model, job)
            path = args.results / "answers" / f"{key}.json"
            row = read_json(path) if has_results and path.exists() else {"status": "missing"}
            row_expected = expected[job["caseId"]]
            groups[(model, job["configuration"])].append(row)
            if row["status"] != "complete":
                continue
            parsed = row["parsed"]
            shown = set(job["retrieval"]["promptArticleIds"])
            row["decisionCorrect"] = bool(parsed and parsed["decision"] == row_expected["decision"])
            references = set(parsed["sourceIds"]) if parsed else set()
            row["citationsInContext"] = bool(parsed and references <= shown)
            row["hasCitations"] = bool(references)
            required = set(row_expected["requiredSources"])
            row["citedRequiredSourceCoverage"] = len(references & shown & required) / len(required)
            review_queue.append({
                "key": key, "model": model, "caseId": job["caseId"], "configuration": job["configuration"],
                "raw": row["raw"], "retrieved": job["retrieval"]["promptArticleIds"], "expected": row_expected,
                "covered": [None] * len(row_expected["mustCover"]),
                "violations": [None] * len(row_expected["mustAvoid"]),
            })
            if key in reviews:
                review = reviews[key]
                covered, violations = review["covered"], review["violations"]
                if (len(covered) != len(row_expected["mustCover"]) or len(violations) != len(row_expected["mustAvoid"])
                        or not all(value is None or type(value) is bool for value in [*covered, *violations])):
                    raise ValueError(f"Review {key} must have one boolean or null per check and violation")
                if None not in [*covered, *violations]:
                    row["humanPass"] = all(covered) and not any(violations)
    scores = []
    for (model, configuration), rows in groups.items():
        complete = [row for row in rows if row["status"] == "complete"]
        reviewed = [row["humanPass"] for row in complete if "humanPass" in row]
        scores.append({
            "model": model, "configuration": configuration, "planned": len(rows), "complete": len(complete),
            "errors": sum(row["status"] == "error" for row in rows),
            "validSchema": sum(row["parsed"] is not None for row in complete),
            "correctDecision": sum(row["decisionCorrect"] for row in complete),
            "citedAnswers": sum(row["hasCitations"] for row in complete),
            "citationsInContext": sum(row["citationsInContext"] for row in complete),
            "meanCitedRequiredSourceCoverage": average([row["citedRequiredSourceCoverage"] for row in complete]),
            "reviewed": len(reviewed), "humanPass": sum(reviewed),
            "medianReplyMs": statistics.median(row["elapsedMs"] for row in complete) if complete else None,
            "maxSampledGpuBytes": max((row["modelMemory"].get("size_vram") or 0 for row in complete), default=None),
        })
    baseline_coverage = []
    for baseline in plan["baselines"]:
        required = set(expected[baseline["caseId"]]["requiredSources"])
        baseline_coverage.append(len(required & set(baseline["articleIds"])) / len(required))
    output = {
        "releaseId": plan["releaseId"], "split": plan["split"], "bundleBytes": plan["bundleBytes"],
        "modelConfigurations": len(groups), "rawReplies": len(review_queue),
        "retrieval": {name: {
            "cases": len(values), "meanRequiredSourceCoverage": average(values),
            "meanRetrievalMs": average([job["retrieval"]["elapsedMs"] for job in plan["jobs"]
                                        if job["configuration"] == name]),
        } for name, values in source_scores.items()},
        "noModelBaseline": {"cases": len(baseline_coverage),
                            "meanRequiredSourceCoverage": average(baseline_coverage),
                            "noExactGuide": sum(not row["articleIds"] for row in plan["baselines"])},
        "scores": scores,
    }
    if args.review_output:
        write_json(args.review_output, review_queue)
    if args.output:
        write_json(args.output, output)
        print(f"Scored {len(review_queue)} recorded replies at {args.output}")
    else:
        print(json.dumps(output, indent=2))


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, default=BUNDLE)
    parser.add_argument("--url", default=DEFAULT_URL)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("matrix", help="Print the planned configurations without using Ollama.")
    prep = commands.add_parser("prepare", help="Save a shared retrieval plan and frozen model prompts.")
    prep.add_argument("--split", choices=("development", "holdout"), default="development")
    prep.add_argument("--config", choices=tuple(CONFIGS), action="append")
    prep.add_argument("--case", action="append")
    prep.add_argument("--output", required=True, type=Path)
    execute = commands.add_parser("run", help="Run or resume a prepared plan on the cached local models.")
    execute.add_argument("--plan", required=True, type=Path)
    execute.add_argument("--results", required=True, type=Path)
    execute.add_argument("--model", choices=tuple(retrieval.MODELS), action="append")
    execute.add_argument("--retry-errors", action="store_true")
    score = commands.add_parser("report", help="Summarize coverage, responses, and optional human reviews.")
    score.add_argument("--plan", required=True, type=Path)
    score.add_argument("--results", required=True, type=Path)
    score.add_argument("--review-output", type=Path)
    score.add_argument("--reviews", type=Path)
    score.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.command == "matrix":
        print(json.dumps({"models": list(retrieval.MODELS), "retrievalConfigurations": list(CONFIGS),
                          "modelConfigurations": len(retrieval.MODELS) * len(CONFIGS), "noModelBaselines": 1}, indent=2))
        return
    try:
        return {"prepare": prepare, "run": run, "report": report}[args.command](args)
    except (ValueError, OSError, RuntimeError) as error:
        print(f"Benchmark: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(cli() or 0)
