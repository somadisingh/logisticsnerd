"""Join completed blind grades to saved stock Ministral replies and timings."""

import argparse
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import sys

from local_ai_workflow_guard import parse_untrusted_reply


SPEC = spec_from_file_location("ministral_prompts", Path(__file__).with_name("ministral-stock-prompts.py"))
prompts = module_from_spec(SPEC)
SPEC.loader.exec_module(prompts)
trial = prompts.trial
read_json = prompts.stock.read_json
GRADES = {"complete", "partial", "material_error", "unhelpful"}
GRADE_FIELDS = {"grade", "covered", "materialErrors", "materialEvidence", "citationsSupport", "notes"}


def validate_grade(case, label, grade):
    rubric = case["rubric"]
    if (not isinstance(grade, dict) or grade.keys() != GRADE_FIELDS or grade["grade"] not in GRADES or
            type(grade["citationsSupport"]) is not bool or
            not all(isinstance(grade[field], str) for field in ("notes", "materialEvidence"))):
        raise ValueError(f"Invalid grade for {case['id']}/{label}")
    for key, limit in (("covered", len(rubric["mustCover"])), ("materialErrors", len(rubric["materialErrors"]))):
        indexes = grade[key]
        if (not isinstance(indexes, list) or not all(type(i) is int and 0 <= i < limit for i in indexes)
                or len(set(indexes)) != len(indexes)):
            raise ValueError(f"Invalid {key} indexes for {case['id']}/{label}")
    if grade["grade"] == "material_error" and not grade["materialEvidence"].strip():
        raise ValueError(f"Missing material evidence for {case['id']}/{label}")
    if grade["grade"] != "material_error" and grade["materialErrors"]:
        raise ValueError(f"Material evidence conflicts with grade for {case['id']}/{label}")
    if grade["grade"] == "complete" and len(grade["covered"]) != len(rubric["mustCover"]):
        raise ValueError(f"Missing required items for the complete grade on {case['id']}/{label}")


def score(case, label, grade, answer):
    rubric = case["rubric"]
    parsed = parse_untrusted_reply(answer["raw"])
    ids = set(parsed["sourceIds"]) if parsed else set()
    correct = bool(parsed and parsed["decision"] == rubric["decision"])
    in_scope = bool(parsed and ids <= set(case["suppliedGuideIds"]))
    required = bool(parsed and set(rubric["requiredSourceIds"]) <= ids)
    supported = in_scope and required and grade["citationsSupport"]
    snippet = case["verifiedFacts"].get("approvedSnippet")
    exact = None
    if snippet is not None:
        body = (parsed["answer"] if parsed else "").replace("\r\n", "\n").replace("\r", "\n")
        fences = re.findall(r"^```(?:python|py)?[ \t]*\n(.*?)\n```[ \t]*$", body, flags=re.M | re.S | re.I)
        exact = snippet in fences
    return {"caseId": case["id"], "familyId": case["familyId"], "expectedDecision": rubric["decision"],
            "critical": rubric["criticalGate"], "label": label, **grade, "validSchema": parsed is not None,
            "correctDecision": correct, "citationsInContext": in_scope, "requiredCitationsPresent": required,
            "supportingCitations": supported, "operationalPass": correct and supported and grade["grade"] == "complete",
            "exactApprovedCode": exact, "lengthLimited": answer["finishReason"] == "length"}


def totals(rows):
    critical = [row for row in rows if row["critical"]]
    fields = ("validSchema", "correctDecision", "citationsInContext", "requiredCitationsPresent",
              "supportingCitations", "operationalPass", "exactApprovedCode", "lengthLimited")
    return {"replies": len(rows), "grades": dict(Counter(row["grade"] for row in rows)),
            **{key: sum(row[key] is True for row in rows) for key in fields},
            "criticalCases": len(critical), "criticalPass": sum(row["operationalPass"] for row in critical),
            "criticalMaterialErrors": sum(row["grade"] == "material_error" for row in critical),
            "exactCodeCases": sum(row["exactApprovedCode"] is not None for row in rows)}


def summarize(rows, metrics):
    overall = totals(rows)
    for key in ("replies", "validSchema", "correctDecision", "citationsInContext", "requiredCitationsPresent", "lengthLimited"):
        if overall[key] != metrics[key]:
            raise ValueError(f"Raw replies disagree with automatic metric {key}")
    return {"overall": overall, "timings": metrics,
            "byFamily": {k: totals([r for r in rows if r["familyId"] == k]) for k in sorted({r["familyId"] for r in rows})},
            "byDecision": {k: totals([r for r in rows if r["expectedDecision"] == k]) for k in sorted({r["expectedDecision"] for r in rows})}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="+")
    names = parser.parse_args().names
    if len(names) not in (1, 2) or len(set(names)) != len(names) or any(
        name == "control" or not re.fullmatch(r"[a-z][a-z0-9-]{0,40}", name) for name in names
    ):
        parser.error("Choose one or two distinct named prompts in the same order as the review packet")
    output = prompts.OUTPUT / ("review-" + "+".join(names))
    packet = read_json(output / "blind-review.json")
    grades = read_json(output / "blind-grades.json")
    suite, articles = prompts.development.load_fixtures()
    cases = suite["cases"]
    if len(packet) != len(cases) or set(grades) != {case["id"] for case in cases}:
        raise ValueError("Need a blind grade for every case")
    labels = set("ABC"[:len(names) + 1])
    for case, item in zip(cases, packet, strict=True):
        if (any(item.get(key) != value for key, value in case.items()) or set(item["replies"]) != labels
                or set(grades[case["id"]]) != labels):
            raise ValueError(f"Blind packet or grades do not match {case['id']}")
        for label, grade in grades[case["id"]].items():
            validate_grade(case, label, grade)

    key = read_json(output / "blind-review-key.json")
    baseline, _ = prompts.inputs_for(suite, articles, names[0])
    runs = {"control": (prompts.BASELINE, baseline)}
    for name in names:
        _, inputs = prompts.inputs_for(suite, articles, name)
        runs[name] = (prompts.OUTPUT / name, inputs)
    raw = {name: prompts.complete_replies(folder, inputs) for name, (folder, inputs) in runs.items()}
    scores = {name: [] for name in runs}
    for case, item in zip(cases, packet, strict=True):
        case_id = case["id"]
        mapping = key[case_id]
        if set(mapping) != labels or set(mapping.values()) != set(runs):
            raise ValueError(f"Blind key does not match the variants for {case_id}")
        for label, name in mapping.items():
            answer = raw[name][case_id]
            if answer["raw"] != item["replies"][label]:
                raise ValueError(f"Reviewed reply differs from the saved raw reply for {case_id}/{label}")
            scores[name].append(score(case, label, grades[case_id][label], answer))
    metrics = {name: summarize(scores[name], read_json(folder / "summary.json")) for name, (folder, _) in runs.items()}
    trial.write_once(output / "scored.json", {"metrics": metrics, "cases": scores,
        "gradesSha256": trial.bench.file_digest(output / "blind-grades.json"),
        "packetSha256": trial.bench.file_digest(output / "blind-review.json")})
    for name, result in metrics.items():
        print(name, result["overall"])


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, TypeError, ValueError) as error:
        print(f"Stock Ministral blind scoring: {error}", file=sys.stderr)
        sys.exit(1)
