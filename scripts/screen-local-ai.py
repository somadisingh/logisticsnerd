"""Download and screen local models against the saved LogisticsNerd baseline."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import platform
import signal
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, sleep
from types import SimpleNamespace

import local_ai_retrieval as retrieval


SPEC = spec_from_file_location("benchmark_local_ai", Path(__file__).with_name("benchmark-local-ai.py"))
bench = module_from_spec(SPEC)
SPEC.loader.exec_module(bench)

CACHE = bench.ROOT / ".local-planning/local-ai"
RUNTIME_VERSION = "0.40.21"
CONFIGURATION = "linear.semantic.retry"
CASE_IDS = frozenset("h01 h02 h03 h04 h05 h06 h08 h09 h10 h12 h13 h14 h15 h17 h18 h28 h30 h31 h32 h36".split())
# Manifest prefixes published for these exact Q4_K_M registry tags.
CANDIDATES = {
    "ministral-3:8b-instruct-2512-q4_K_M": "1922accd5827",
    "granite4.2:8b-q4_K_M": "f586c02fdecd",
    "nemotron-3-nano:4b-q4_K_M": "6cc467f05439",
    "olmo-3:7b-instruct-q4_K_M": "ea72df8c85d7",
    "phi4-mini:3.8b-q4_K_M": "78fad5d182a7",
    "lfm3:1.7b-q4_K_M": "b36a103fe2f8",
}
LOOPBACK_PROFILE = '(version 1) (allow default) (deny network-outbound) (allow network-outbound (remote ip "localhost:*"))'
GENERATION_FIELDS = (
    "done_reason", "total_duration", "load_duration", "prompt_eval_count", "prompt_eval_cached_count",
    "prompt_eval_duration", "eval_count", "eval_duration",
)


def screen_plan(source, *, full_model=None):
    path = source / "plan.json"
    original, _ = bench.plan_in(SimpleNamespace(plan=path, bundle=bench.BUNDLE), check_harness=True)
    metadata = bench.read_json(source / "results/run.json")
    source_digest = bench.file_digest(path)
    if (metadata["planSha256"] != source_digest or metadata["runtimeVersion"] != RUNTIME_VERSION
            or original["options"] != bench.OPTIONS or metadata["modelDigests"] != original["models"]
            or original["split"] != "holdout" or set(original["models"]) != set(retrieval.MODELS)):
        raise ValueError("The saved baseline is not the expected four-model holdout run")
    if full_model:
        expected_jobs = {(case, configuration) for case in original["caseIds"] for configuration in bench.CONFIGS}
        actual_jobs = {(job["caseId"], job["configuration"]) for job in original["jobs"]}
        if (len(original["caseIds"]) != 37 or set(original["configurations"]) != set(bench.CONFIGS)
                or actual_jobs != expected_jobs or len(original["jobs"]) != 925):
            raise ValueError("The full baseline must have all 37 cases and 25 configurations")
        artifact = CACHE / "model-screen/artifacts" / f"{full_model.replace(':', '-')}.json"
        digest = bench.read_json(artifact)["digest"]
        if len(digest) != 64 or not digest.startswith(CANDIDATES[full_model]):
            raise ValueError(f"The saved screening artifact for {full_model} has an unexpected digest")
        return {
            **original,
            "sourcePlanSha256": source_digest,
            "models": {**original["models"], full_model: digest},
            "newModelThink": False,
        }
    case_ids = [case_id for case_id in original["caseIds"] if case_id[:3] in CASE_IDS]
    jobs = [job for job in original["jobs"]
            if job["configuration"] == CONFIGURATION and job["caseId"] in case_ids]
    if {job["caseId"][:3] for job in jobs} != CASE_IDS or len(jobs) != len(CASE_IDS):
        raise ValueError("The baseline is missing one or more of the 20 priority prompts")
    return {
        **original,
        "sourcePlanSha256": source_digest,
        "configurations": [CONFIGURATION],
        "caseIds": case_ids,
        "jobs": jobs,
        "baselines": [row for row in original["baselines"] if row["caseId"] in case_ids],
        "models": {**original["models"], **CANDIDATES},
        "newModelThink": False,
    }


def write_or_verify(path, value):
    if path.exists():
        if bench.read_json(path) != value:
            raise ValueError(f"{path} belongs to different inputs. Choose a new --output directory.")
    else:
        bench.write_json(path, value)


def answer_path(output, model, job):
    return output / "results/answers" / f"{bench.result_key(model, job)}.json"


def baseline_replies(source, plan):
    for model in retrieval.MODELS:
        for job in plan["jobs"]:
            path = answer_path(source, model, job)
            row = bench.read_json(path)
            if (row["status"], row["model"], row["caseId"], row["configuration"], row["key"]) != (
                "complete", model, job["caseId"], job["configuration"], path.stem,
            ):
                raise ValueError(f"Unexpected saved baseline reply in {path}")
            yield model, job, {**row, "origin": "saved baseline"}


def runtime_env():
    env = {key: value for key, value in os.environ.items() if not key.startswith("OLLAMA_")}
    env.update(OLLAMA_HOST="127.0.0.1:" + os.environ.get("LOGISTICS_BENCH_PORT", "11437"),
               OLLAMA_MODELS=str(Path(os.environ.get("LOGISTICS_BENCH_MODELS", CACHE / "models")).expanduser().resolve()),
               OLLAMA_NO_CLOUD="1", OLLAMA_NOPRUNE="1", OLLAMA_NUM_PARALLEL="1", OLLAMA_MAX_LOADED_MODELS="1",
               OLLAMA_CONTEXT_LENGTH=str(bench.OPTIONS["num_ctx"]))
    return env


def reachable(endpoint):
    try:
        with socket.create_connection(endpoint, timeout=0.5):
            return True
    except ConnectionRefusedError:
        return False


@contextmanager
def server(runtime, env, log_path, *, offline):
    host, port = env["OLLAMA_HOST"].split(":")
    endpoint = (host, int(port))
    if reachable(endpoint):
        raise RuntimeError(f"Benchmark port {port} is occupied. Set LOGISTICS_BENCH_PORT to an unused port.")
    command = [str(runtime), "serve"]
    if offline:
        command = ["/usr/bin/sandbox-exec", "-p", LOOPBACK_PROFILE, *command]
    with log_path.open("a", encoding="utf-8") as log:
        log.write(f"\n=== {datetime.now(timezone.utc).isoformat()} ===\n")
        log.flush()
        process = subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            for _ in range(80):
                if process.poll() is not None:
                    raise RuntimeError(f"Ollama exited during startup. See {log_path}")
                if reachable(endpoint):
                    break
                sleep(0.25)
            else:
                raise RuntimeError(f"Ollama did not start. See {log_path}")
            client = bench.Ollama(f"http://{env['OLLAMA_HOST']}")
            if client.version != RUNTIME_VERSION:
                raise ValueError(f"Expected Ollama {RUNTIME_VERSION}, got {client.version}")
            yield client, process.pid
        finally:
            if process.poll() is None:
                process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()


def provision(runtime, env, output, model, expected_digest):
    # This server handles public weights only. It is stopped before sending prompts.
    with server(runtime, env, output / "logs/provision-server.log", offline=False) as (client, _):
        if model not in client.tags:
            path = output / "logs" / f"{model.replace(':', '-')}-download.log"
            print(f"Downloading {model}. Download log: {path}", flush=True)
            with path.open("ab") as log:
                download = subprocess.run([str(runtime), "pull", model], env={**env, "NO_COLOR": "1"},
                                          stdout=log, stderr=subprocess.STDOUT)
            if download.returncode:
                raise RuntimeError(f"Download failed for {model}. See {path}")
            client = bench.Ollama(client.url)
        digest = client.verify(model, expected_digest)
        artifact = next(row for row in client.call("/api/tags")["models"] if row["name"] == model)
        if artifact["digest"] != digest:
            raise ValueError(f"Cached digest changed while reading {model}")
        write_or_verify(output / "artifacts" / f"{model.replace(':', '-')}.json",
                        {key: artifact[key] for key in ("name", "size", "digest", "details")})
        return digest


def system_stat(command):
    try:
        return subprocess.run(command, check=True, capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def process_tree(server_pid):
    table = system_stat(["/bin/ps", "-axo", "pid=,ppid=,time=,rss="])
    if not table:
        return {}
    rows = {}
    for line in table.splitlines():
        try:
            pid, parent, cpu_time, rss = line.split()
            seconds = sum(float(unit) * 60 ** i for i, unit in enumerate(reversed(cpu_time.split(":"))))
            rows[int(pid)] = int(parent), seconds, int(rss)
        except ValueError:
            continue
    tree = {server_pid}
    while True:
        children = {pid for pid, (parent, _, _) in rows.items() if parent in tree}
        if children <= tree:
            return {pid: rows[pid][1:] for pid in tree if pid in rows}
        tree |= children


def measure_reply(client, server_pid, model, job, plan):
    before = process_tree(server_pid)
    start = perf_counter()
    reply = client.call("/api/chat", {
        "model": model, "messages": job["messages"], "format": retrieval.RESPONSE_SCHEMA,
        "think": plan["newModelThink"], "options": plan["options"], "keep_alive": "6m", "stream": False,
    })
    elapsed = perf_counter() - start
    after = process_tree(server_pid)
    try:
        loaded = next((row for row in client.running() if row["name"] == model), {})
        memory_error = None
    except RuntimeError as error:
        loaded = {}
        memory_error = str(error)
    raw = reply["message"].get("content", "")
    cpu = sum(after[pid][0] - before[pid][0] for pid in before) if before and before.keys() == after.keys() else None
    return {
        "status": "complete", "raw": raw, "parsed": retrieval.parse_reply(raw), "elapsedMs": round(elapsed * 1000, 3),
        "modelMemory": {key: loaded.get(key) for key in ("runner", "size", "size_vram", "context_length")},
        "memorySampleError": memory_error, "createdAt": reply.get("created_at"),
        "processCpuSeconds": round(cpu, 3) if cpu is not None else None,
        "summedProcessRssKiB": sum(rss for _, rss in after.values()) if after else None,
        "thinkingReturned": bool(reply["message"].get("thinking")),
        "generation": {key: reply.get(key) for key in GENERATION_FIELDS},
    }


def run_model(runtime, env, output, model, digest, jobs, plan):
    name = model.replace(":", "-")
    full_matrix = len(plan["configurations"]) > 1
    with server(runtime, env, output / "logs" / f"{name}-runtime.log", offline=True) as (client, server_pid):
        installed = client.verify(model, digest)
        client.require_idle()
        model_info = client.call("/api/show", {"model": model})
        bench.write_json(output / "artifacts" / f"{name}-runtime.json", {
            "digest": installed, "runtimeVersion": client.version, "capabilities": model_info.get("capabilities"),
            "thinking": model_info.get("thinking"), "thinkRequested": plan["newModelThink"],
            "template": model_info.get("template"), "parameters": model_info.get("parameters"),
            "swapBefore": system_stat(["/usr/sbin/sysctl", "-n", "vm.swapusage"]),
        }, replace=True)
        for number, job in enumerate(jobs, 1):
            path = answer_path(output, model, job)
            previous = bench.read_json(path) if path.exists() else {}
            row = {"key": path.stem, "model": model, "modelDigest": installed,
                   "origin": "full benchmark" if full_matrix else "screen",
                   "configuration": job["configuration"], "caseId": job["caseId"],
                   "attempt": previous.get("attempt", 0) + 1, "firstRequestInSession": number == 1}
            try:
                row.update(measure_reply(client, server_pid, model, job, plan))
            except RuntimeError as error:
                row.update(status="error", error=str(error))
                bench.write_json(path, row, replace=True)
                raise
            bench.write_json(path, row, replace=True)
            if not full_matrix or number % 10 == 0 or number == len(jobs):
                print(f"{model}: {number}/{len(jobs)} saved this run ({job['caseId'][:3]})", flush=True)
        client.unload(model)
        info_path = output / "artifacts" / f"{name}-runtime.json"
        info = bench.read_json(info_path)
        info["swapAfter"] = system_stat(["/usr/sbin/sysctl", "-n", "vm.swapusage"])
        bench.write_json(info_path, info, replace=True)


def pending_jobs(output, model, plan):
    for job in plan["jobs"]:
        path = answer_path(output, model, job)
        if not path.exists() or bench.read_json(path)["status"] != "complete":
            yield job


def score(output):
    with TemporaryDirectory(dir=output) as temp:
        staging = Path(temp)
        bench.report(SimpleNamespace(plan=output / "plan.json", bundle=bench.BUNDLE, results=output / "results",
                                     reviews=None, output=staging / "scorecard.json", review_output=staging / "review.json"))
        for name in ("scorecard.json", "review.json"):
            os.replace(staging / name, output / name)


def run(args, plan, controls):
    output = args.output.resolve()
    if output == args.source.resolve():
        raise ValueError("The screen needs an output directory separate from the original benchmark")
    output.mkdir(parents=True, exist_ok=True)
    with (output / "run.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError(f"A screen is already running in {output}") from error
        write_or_verify(output / "plan.json", plan)
        write_or_verify(output / "results/run.json", {
            "planSha256": bench.file_digest(output / "plan.json"), "runtimeVersion": RUNTIME_VERSION,
            "sourcePlanSha256": plan["sourcePlanSha256"],
        })
        for model, job, row in controls:
            write_or_verify(answer_path(output, model, job), row)
        model = args.model
        pending = list(pending_jobs(output, model, plan))
        print(f"Output: {output}\n{model}: {len(pending)} replies to run. {len(controls)} baseline replies reused.",
              flush=True)
        try:
            if pending:
                runtime = Path(os.environ.get("LOGISTICS_BENCH_OLLAMA", CACHE / f"runtime-{RUNTIME_VERSION}/ollama")).expanduser().resolve()
                env = runtime_env()
                if (platform.system() != "Darwin" or not Path("/usr/bin/sandbox-exec").is_file()
                        or not os.access(runtime, os.X_OK) or not Path(env["OLLAMA_MODELS"]).is_dir()):
                    raise RuntimeError("The screen needs the cached macOS Ollama runtime, model directory and sandbox-exec")
                (output / "logs").mkdir(exist_ok=True)
                bench.write_json(output / "host.json", {
                    "os": platform.system(), "osRelease": platform.release(), "architecture": platform.machine(),
                    "hardwareModel": system_stat(["/usr/sbin/sysctl", "-n", "hw.model"]),
                    "unifiedMemoryBytes": system_stat(["/usr/sbin/sysctl", "-n", "hw.memsize"]),
                }, replace=True)
                digest = provision(runtime, env, output, model, plan["models"][model])
                print(f"Running {model} offline", flush=True)
                run_model(runtime, env, output, model, digest, pending, plan)
        finally:
            score(output)
        missing = len(list(pending_jobs(output, model, plan)))
        print(f"Scorecard and raw replies: {output}", flush=True)
        if missing:
            print(f"{missing} replies remain. Run the same command again to resume.", file=sys.stderr, flush=True)
        return 1 if missing else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=CACHE / "heldout-full.NOXjtc")
    parser.add_argument("--output", type=Path, help="Use a different result directory.")
    parser.add_argument("--model", choices=CANDIDATES, help="Download and run one candidate.")
    parser.add_argument("--full", action="store_true", help="Use the complete saved matrix for one screened candidate.")
    parser.add_argument("--check", action="store_true", help="Verify saved inputs without starting Ollama or creating output.")
    args = parser.parse_args()
    if (args.full or not args.check) and args.model is None:
        parser.error("--model is required for a run or full-matrix input check")
    if args.output is None:
        args.output = (CACHE / "model-full" / args.model.replace(":", "-")) if args.full else CACHE / "model-screen"
    try:
        plan = screen_plan(args.source, full_model=args.model if args.full else None)
        controls = list(baseline_replies(args.source, plan))
        if args.check:
            print(f"Verified {len(plan['jobs'])} prompts and {len(controls)} saved replies. Output: {args.output}")
            for model in (args.model,) if args.model else CANDIDATES:
                print(f"{model}  {plan['models'][model]}")
            return 0
        return run(args, plan, controls)
    except KeyboardInterrupt:
        print("\nPaused. Run the same command again to resume from saved replies.", file=sys.stderr)
        return 130
    except (KeyError, OSError, ValueError, RuntimeError) as error:
        print(f"Model screen: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
