from contextlib import redirect_stdout, redirect_stderr
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import json
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import local_ai_retrieval as retrieval

BENCH_SPEC = spec_from_file_location("benchmark_local_ai", ROOT / "scripts/benchmark-local-ai.py")
bench = module_from_spec(BENCH_SPEC)
BENCH_SPEC.loader.exec_module(bench)


class RetrievalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = retrieval.load_bundle(bench.BUNDLE, "development")

    def make_index(self, candidates=(), embed=None):
        index = retrieval.GuideIndex(self.bundle["releaseId"], [*self.bundle["articles"], *candidates], embed)
        self.addCleanup(index.close)
        return index

    def test_complete_matrix(self):
        ids = {configuration.id for configuration in retrieval.CONFIGURATIONS}
        self.assertEqual(len(ids), 25)
        self.assertEqual(len(ids) * len(retrieval.MODELS), 100)
        self.assertIn("conditional-branching.hybrid.retry", ids)

    def test_exact_guide_and_bounded_retry(self):
        index = self.make_index()
        case = {"route": "/shipments.html", "question": "Where can I find Available to plan?", "snapshot": {}}
        trace = index.retrieve(case, retrieval.Configuration("conditional", "keyword", True))
        self.assertEqual(trace["path"], "direct")
        self.assertEqual(trace["articleIds"], ["shipping.plan-quantity"])
        self.assertFalse(trace["retryUsed"])
        case["question"] = "Zorvex indeterminate"
        with patch.object(index, "search", wraps=index.search) as search:
            retry = index.retrieve(case, retrieval.Configuration("linear", "keyword", True))
            self.assertTrue(retry["retryUsed"])
            self.assertEqual(search.call_count, 2)

    def test_branch_selects_each_named_area(self):
        index = self.make_index()
        case = {"route": "/purchasing.html", "question": "How do I record a receipt and dispatch a shipment?", "snapshot": {}}
        trace = index.retrieve(case, retrieval.Configuration("branching", "keyword"))
        self.assertEqual(trace["path"], "branching")
        self.assertIn("receiving", trace["areas"])
        self.assertIn("shipping", trace["areas"])
        self.assertTrue({"receiving", "shipping"} <= {index.articles[row]["area"] for row in trace["articleIds"]})

    def test_retired_duplicate_is_excluded_before_indexing(self):
        overlay = {"id": "shipping.dispatch", "releaseId": "fixture-retired-release"}
        index = self.make_index([overlay])
        self.assertEqual(index.excluded, ["fixture-retired-release:shipping.dispatch"])
        self.assertEqual(index.articles["shipping.dispatch"]["releaseId"], self.bundle["releaseId"])

    def test_semantic_and_hybrid_use_the_cached_document_index(self):
        calls = []

        def embed(inputs):
            calls.append(list(inputs))
            return [[1, 0] if "dispatch" in item.casefold() else [0, 1] for item in inputs]

        index = self.make_index(embed=embed)
        index.prepare_semantic()
        case = {"route": "/shipments.html", "question": "Dispatch shipment", "snapshot": {}}
        for mode in ("semantic", "hybrid"):
            self.assertIn("shipping.dispatch", index.retrieve(case, retrieval.Configuration("linear", mode))["articleIds"])
        self.assertEqual(len(calls[0]), len(self.bundle["articles"]))
        self.assertEqual([len(call) for call in calls], [31, 1, 1])
        self.assertTrue(calls[1][0].startswith("task: search result | query: "))

    def test_evaluation_labels_and_oversize_guides_stay_out_of_prompts(self):
        article = {**self.bundle["articles"][0], "summary": "X" * retrieval.MAX_INPUT_BYTES}
        case = {"id": "gold-only-case-id", "question": "How do I dispatch?", "route": "/shipments.html",
                "snapshot": {"outstanding": 6}, "tags": ["gold-only-tag"], "expected": {"answer": "gold-only-answer"}}
        messages, included = retrieval.messages_for(retrieval.public_case(case), [article["id"]], {article["id"]: article})
        self.assertFalse(included)
        request = json.loads(messages[-1]["content"])
        self.assertEqual(request["verifiedSnapshot"], {"outstanding": 6})
        self.assertEqual(request["guides"], [])
        self.assertNotIn("gold-only", json.dumps(messages))

    def test_reply_schema_and_numeric_loopback_requirement(self):
        self.assertIsNone(retrieval.parse_reply('{"decision":"act","answer":"Done","steps":[],"sourceIds":[]}'))
        self.assertIsNone(retrieval.parse_reply('{"decision":"guide","answer":"Done","steps":[],"sourceIds":[4]}'))
        self.assertIsNotNone(retrieval.parse_reply('{"decision":"clarify","answer":"Which order?","steps":[],"sourceIds":[]}'))
        for url in ("https://127.0.0.1", "http://example.com", "http://user@127.0.0.1", "http://127.0.0.1?target=example.com"):
            with self.assertRaises(ValueError):
                bench.Ollama(url)


class FakeOllama:
    version = "fixture-runtime"
    calls = 0
    fail_next = False

    def __init__(self, _url):
        pass

    def running(self):
        return []

    def require_idle(self):
        pass

    def verify(self, name, digest):
        return digest

    def unload(self, model):
        pass

    def chat(self, model, messages):
        type(self).calls += 1
        if type(self).fail_next:
            type(self).fail_next = False
            raise RuntimeError("fixture load failure")
        return {"message": {"content": '{"decision":"guide","answer":"Review the draft.","steps":[],"sourceIds":[]}'}}, 50


class ResultTest(unittest.TestCase):
    @patch.object(bench, "Ollama", FakeOllama)
    def test_resume_and_grade_after_runtime_failure(self):
        FakeOllama.calls = 0
        FakeOllama.fail_next = True
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            root = Path(folder)
            common = {"bundle": bench.BUNDLE, "url": bench.DEFAULT_URL}
            plan = root / "plan.json"
            bench.prepare(SimpleNamespace(**common, split="development", config=["direct"],
                                          case=["d01-split-6-now-4-later", "d02-two-suppliers-two-carriers"], output=plan))
            result_dir = root / "results"
            model = next(iter(retrieval.MODELS))
            args = SimpleNamespace(**common, plan=plan, results=result_dir, model=[model], retry_errors=False)
            self.assertEqual(bench.run(args), 2)
            self.assertEqual(FakeOllama.calls, 1)
            args.retry_errors = True
            self.assertEqual(bench.run(args), 0)
            self.assertEqual(FakeOllama.calls, 3)
            self.assertEqual(bench.run(args), 0)
            self.assertEqual(FakeOllama.calls, 3)
            output = root / "report.json"
            review = root / "review.json"
            bench.report(SimpleNamespace(**common, plan=plan, results=result_dir, output=output,
                                         review_output=review, reviews=None))
            group = next(row for row in bench.read_json(output)["scores"] if row["model"] == model)
            self.assertEqual(group["complete"], 2)
            self.assertEqual(group["validSchema"], 2)
            self.assertEqual(len(bench.read_json(review)), 2)
            self.assertEqual(sorted(bench.read_json(path)["attempt"] for path in (result_dir / "answers").glob("*.json")), [1, 2])


if __name__ == "__main__":
    unittest.main()
