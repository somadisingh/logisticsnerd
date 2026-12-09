"""Build equally sized matched-state and paraphrase additions to the audited corpus."""

from collections import Counter
from decimal import Decimal
import json

import local_ai_qlora as trial
from local_ai_retrieval import encode, phrase
from local_ai_workflow_facts import capacity_snippet
from local_ai_workflow_guard import parse_untrusted_reply


ARMS = ("matched-state", "paraphrase")
BASE = trial.EXPANDED_RUN.with_name("ministral-corrected-supervision")
PAIRS = trial.bench.BUNDLE / "ministral-augmentation-pairs.json"
PROJECTIONS = {
    "write_response": {"request_key_retained"},
    "already_on_draft_units": {"available_to_plan_units", "eligible_units", "shortfall_units", "approved_snippet"},
    "price_basis": {"unit_price_minor"},
    "snapshot_state": {"available_to_plan_units", "eligible_units", "shortfall_units"},
}


def example(group, anchor, state_index, paraphrase, articles):
    state = group["states"][state_index]
    field = group["field"]
    value = state["value"]
    facts = {key: item.format_map(anchor) if isinstance(item, str) else item for key, item in group["facts"].items()}
    if field in facts:
        raise ValueError(f"Both fixed and variable values in {group['id']}")
    facts[field] = value.format_map(anchor) if isinstance(value, str) else value
    if field == "write_response":
        facts["request_key_retained"] = value == "unknown"
    elif field == "already_on_draft_units":
        cap = max(0, facts["remaining_reserved_units"] - value)
        request = facts["requested_units"]
        facts.update(available_to_plan_units=cap, eligible_units=min(cap, request), shortfall_units=max(0, request - cap),
                     approved_snippet=capacity_snippet(cap, request))
    elif field == "price_basis":
        minor = Decimal(facts["quoted_decimal_amount"]) * 100
        if facts["currency"] != "USD" or minor != minor.to_integral_value() or minor <= 0:
            raise ValueError("Expected a confirmed USD amount with exact minor units")
        facts["unit_price_minor"] = int(minor) if value == "per_unit" else None
    elif field == "snapshot_state":
        facts["available_to_plan_units"] = facts["displayed_available_to_plan_units"] if value == "current" else None
        if value == "current":
            cap, request = facts["available_to_plan_units"], facts["requested_units"]
            facts.update(eligible_units=min(cap, request), shortfall_units=max(0, request - cap))
    context = {**anchor, **facts}
    ids = group["guideIds"]
    guides = [{key: articles[guide][key] for key in ("id", "steps", "constraints")} for guide in ids]
    question = group["paraphrase" if paraphrase else "question"].format_map(anchor)
    answer = {"decision": state["decision"], "answer": state["answer"].format_map(context),
              "steps": [step.format_map(context) for step in state["steps"]], "sourceIds": state["sourceIds"]}
    raw = encode(answer)
    if (len(set(ids)) != len(ids) or len(ids) > trial.retrieval.MAX_GUIDES or parse_untrusted_reply(raw) is None
            or not answer["sourceIds"] or not set(answer["sourceIds"]) <= set(ids)):
        raise ValueError(f"Invalid target or guide IDs in {group['id']}")
    if answer["decision"] == "clarify" and (answer["answer"].count("?") != 1 or answer["steps"]):
        raise ValueError(f"Invalid clarification in {group['id']}")
    if answer["decision"] != "clarify" and len(answer["steps"]) < 2:
        raise ValueError(f"Incomplete procedure in {group['id']}")
    snippet = facts.get("approved_snippet")
    if snippet and f"```python\n{snippet}\n```" not in answer["answer"]:
        raise ValueError(f"Missing approved snippet in {group['id']}")
    user = {"screen": group["screen"], "question": question, "verifiedFacts": facts, "guides": guides}
    return user, answer, {"messages": [{"role": "system", "content": trial.SYSTEM},
        {"role": "user", "content": encode(user)}, {"role": "assistant", "content": raw}]}


def prepare(output, suite, articles):
    manifest = trial.bench.read_json(BASE / "dataset.json")
    base = {}
    for split, digest in manifest["dataSha256"].items():
        path = BASE / "data" / f"{split}.jsonl"
        if trial.bench.file_digest(path) != digest:
            raise ValueError(f"The corrected {split} data changed")
        base[split] = trial.read_lines(path)
    lineage = trial.read_lines(BASE / "lineage.jsonl")
    base_ids = [row["id"] for row in lineage if row["split"] == "train"]
    if len(base_ids) != 96 or manifest["rows"] != {"train": 96, "valid": 24}:
        raise ValueError("The audited training or validation count changed")
    groups = trial.bench.read_json(PAIRS)
    avoided = {phrase(case["question"]) for case in suite["cases"]}
    avoided.update(phrase(json.loads(row["messages"][1]["content"])["question"])
                   for data in base.values() for row in data)
    if len(groups) != 8 or len({group["id"] for group in groups}) != 8:
        raise ValueError("Expected eight independent addition groups")

    signatures = {}
    for arm in ARMS:
        data, trace = [], []
        all_questions, distribution = set(), Counter()
        for i, group in enumerate(groups):
            if len(group["anchors"]) != 2 or len(group["states"]) != 2:
                raise ValueError(f"Expected exactly two anchors and states in {group['id']}")
            for j, anchor in enumerate(group["anchors"]):
                same_state = (i + j) % 2
                pair = [example(group, anchor, k if arm == "matched-state" else same_state,
                                arm == "paraphrase" and k == 1, articles) for k in range(2)]
                x, y = (row[0] for row in pair)
                questions = {phrase(row[0]["question"]) for row in pair}
                if questions & (avoided | all_questions):
                    raise ValueError(f"Repeated anchor or evaluation question in {group['id']}")
                all_questions.update(questions)
                if arm == "matched-state":
                    a, b = x["verifiedFacts"], y["verifiedFacts"]
                    delta = {key for key in a.keys() | b.keys() if a.get(key) != b.get(key)}
                    field = group["field"]
                    if x["question"] != y["question"] or field not in delta or delta - {field} - PROJECTIONS.get(field, set()):
                        raise ValueError(f"Confounded state pair in {group['id']}")
                elif x["verifiedFacts"] != y["verifiedFacts"] or pair[0][1] != pair[1][1] or len(questions) != 2:
                    raise ValueError(f"Confounded paraphrase pair in {group['id']}")
                for k, (user, answer, row) in enumerate(pair):
                    data.append(row)
                    trace.append({"id": f"aug-{group['id']}-{j}-{k}", "group": group["id"], "anchor": j,
                                  "state": k if arm == "matched-state" else same_state,
                                  "decision": answer["decision"], "steps": len(answer["steps"]),
                                  "approvedCode": bool(user["verifiedFacts"].get("approved_snippet"))})
                    distribution[(answer["decision"], len(answer["steps"]), trace[-1]["approvedCode"])] += 1
        path = output / arm
        trial.write_lines(path / "data/train.jsonl", [*base["train"], *data])
        trial.write_lines(path / "data/valid.jsonl", base["valid"])
        trial.write_lines(path / "addition-lineage.jsonl", trace)
        trial.write_lines(path / "training-ids.jsonl", [{"id": name} for name in base_ids + [row["id"] for row in trace]])
        signatures[arm] = distribution
    if signatures[ARMS[0]] != signatures[ARMS[1]]:
        raise ValueError("Decision, step depth or code coverage differs between arms")
    return {"base": manifest, "pairFileSha256": trial.bench.file_digest(PAIRS), "additionRows": 32, "trainRows": 128,
            "validRows": 24, "additionDecisions": dict(Counter(row["decision"] for row in trace)),
            "proceduralGuideRows": sum(row["decision"] == "guide" and row["steps"] >= 2 for row in trace),
            "exactCopyRows": sum(row["approvedCode"] for row in trace),
            "trainSha256": {arm: trial.bench.file_digest(output / arm / "data/train.jsonl") for arm in ARMS}}
