"""Build the corrected train/validation split from the reviewed supervision rows."""

from collections import Counter
from hashlib import sha256
from itertools import islice
import json
from pathlib import Path
import re

import local_ai_qlora as trial
from local_ai_retrieval import encode, phrase
from local_ai_workflow_facts import capacity_snippet
from local_ai_workflow_guard import parse_untrusted_reply


SOURCE = trial.EXPANDED_DATA
CORRECTIONS = trial.bench.BUNDLE / "ministral-supervision-corrections.json"
SPLIT_SIZE = {"train": 96, "valid": 24}
SOURCE_ROWS_SHA256 = "24b9ad9c6a913958afbadd39e4127a1f78ff520440f80d942a7e80ac877594fc"
ALIASES = {
    "po": "purchase_order_ref", "purchaseOrder": "purchase_order_ref", "poLine": "purchase_line_ref",
    "onApprovedLine": "purchase_line_ref", "order": "order_ref", "priorOrder": "previous_order_ref",
    "intendedOrder": "intended_order_ref", "wantedOrder": "intended_order_ref", "draft": "draft_ref",
    "shipment": "shipment_ref", "reservation": "reservation_ref", "requested": "requested_units",
    "availableToPlan": "available_to_plan_units", "currentCap": "available_to_plan_units", "currentOrderCap": "available_to_plan_units",
    "orderCap": "available_to_plan_units", "cap": "available_to_plan_units", "visibleCap": "displayed_available_to_plan_units",
    "shownCap": "displayed_available_to_plan_units", "onDraft": "already_on_draft_units", "outstanding": "current_outstanding_units",
    "poOutstanding": "current_outstanding_units", "actualOutstanding": "current_outstanding_units",
    "carrierNow": "carrier_now", "carrierLater": "carrier_later", "unreceived": "unreceived_units",
    "tracking": "tracking_ref", "label": "label_ref", "savedLinesReady": "draft_lines_ready",
    "unitPriceMinor": "unit_price_minor", "newUnitMinor": "unit_price_minor", "chargeType": "price_basis",
    "priced": "priced_units", "pricedQuantity": "priced_units", "availableQuantity": "offer_capacity_units",
    "expiryLocal": "quote_expiry_local", "expiresLocal": "quote_expiry_local", "expiresOn": "quote_expiry_date",
    "expiryTime": "quote_expiry_local_time", "deliveryDate": "expected_delivery_date", "receivedOn": "received_date",
    "receivedQuantity": "received_units", "receivedHere": "received_units", "deliveryReference": "physical_delivery_ref",
    "sameGoods": "same_physical_delivery", "duplicateReported": "duplicate_warning", "oldQuote": "previous_quote_ref",
    "onHand": "on_hand_units", "warehouseReserved": "reserved_units", "eventTime": "event_time_local",
    "quoteExpired": "quote_expired", "approvedSnippet": "approved_snippet",
}
RECEIPT_WORDS = {"doc", "dock", "receive", "receipt", "delivery", "portion"}


def facts_for(row, correction):
    old = row["verifiedFacts"]
    aliases = dict(ALIASES)
    receipt = row["screen"] == "/purchasing.html" and bool(RECEIPT_WORDS & set(row["id"].split("-")))
    if receipt:
        aliases.update(dict.fromkeys(("slip", "ref", "reference", "receipt", "newReference", "originalReference"), "physical_delivery_ref"))
        aliases.update({"date": "received_date", "units": "received_units", "quantity": "received_units", "priorReference": "previous_physical_delivery_ref"})
    if row["screen"] == "/shipments.html":
        aliases.update({"date": "dispatch_date", "remaining": "remaining_reserved_units", "ready": "eligible_units",
                        "confirmedAvailable": "available_to_plan_units", "drafts": "draft_refs", "event": "event_type"})
    if "unitPriceMinor" in old or "newUnitMinor" in old:
        aliases.update({"available": "offer_capacity_units", "expected": "expected_delivery_date"})
    facts = {}
    for key, value in old.items():
        name = aliases.get(key) or re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", key).lower()
        if name in facts:
            raise ValueError(f"Conflicting canonical fields in {row['id']}: {name}")
        facts[name] = value

    if any(old.get(key) is True for key in ("switchFailed", "failedSwitch")):
        facts.update(order_switch="failed", snapshot_state="previous_selection")
        if "previous_order_ref" in facts:
            facts["loaded_order_ref"] = facts["previous_order_ref"]
    elif any(old.get(key) is True for key in ("viewStale", "pageStale", "reservationViewStale", "loadedOldState")):
        facts["snapshot_state"] = "stale"
    if any(old.get(key) is True for key in ("committedMessage", "postAcknowledged", "saveAcknowledged")):
        facts["write_response"] = "acknowledged"
    elif any(old.get(key) is True for key in ("requestUncertain", "replyUncertain", "responseUncertain", "resultUncertain", "submissionUncertain")) or old.get("saveOutcome") == "unconfirmed":
        facts["write_response"] = "unknown"
    if any(old.get(key) is True for key in ("refreshFailed", "workspaceRefreshFailed", "viewReloadFailed")):
        facts["workspace_read"] = "failed"
    if receipt and old.get("formOpen") is True:
        facts["receipt_form_state"] = "original_open"
    if receipt and old.get("formOpen") is False:
        facts["request_key_retained"] = False
    if row["id"] == "ex-dock-document-unsupported":
        facts["physical_delivery_ref"] = facts.pop("prior_slip")
    if row["id"] == "ex-physical-portion-guide":
        facts["purchase_line_ref"] = facts.pop("line")
    if row["id"] == "ex-reservation-location-choice-clarify":
        facts["requested_units"] = facts.pop("quantity")
        facts["reservations"] = [{"reservation_ref": ref, "location": place, "available_to_plan_units": cap}
                                 for ref, place, cap in facts.pop("options")]
    if "unit_price_minor" in facts:
        facts["price_basis"] = "per_unit"
    if "requested" in correction:
        facts["requested_units"] = correction["requested"]
    cap = facts.get("available_to_plan_units")
    request = facts.get("requested_units")
    if type(cap) is int and type(request) is int:
        if min(cap, request) < 0:
            raise ValueError(f"Negative planning quantity in {row['id']}")
        if facts.get("snapshot_state") in {"stale", "previous_selection"}:
            raise ValueError(f"Current planning quantity on stale state in {row['id']}")
        facts.update(eligible_units=min(cap, request), shortfall_units=max(0, request - cap))
    if correction.get("code"):
        facts["approved_snippet"] = capacity_snippet(cap, request)
    return facts


def prepare(output, suite, articles):
    # The old source file also contains the reserved split after these rows.
    # Stop at the audited boundary and avoid parsing or hashing the reserved portion.
    with SOURCE.open("rb") as handle:
        source_rows = list(islice(handle, sum(SPLIT_SIZE.values())))
    source_digest = sha256(b"".join(source_rows)).hexdigest()
    if source_digest != SOURCE_ROWS_SHA256:
        raise ValueError("The audited training and validation source rows changed")
    rows = [json.loads(line) for line in source_rows]
    repairs = trial.bench.read_json(CORRECTIONS)
    counts = Counter((row["split"], row["decision"]) for row in rows)
    expected = {(split, mode): size // 4 for split, size in SPLIT_SIZE.items() for mode in trial.retrieval.MODES}
    if counts != expected or len({row["id"] for row in rows}) != len(rows):
        raise ValueError("The training and validation boundary or route balance changed")
    if not set(repairs) <= {row["id"] for row in rows}:
        raise ValueError("Unknown corrected target ID")
    families = {split: {row["family"] for row in rows if row["split"] == split} for split in SPLIT_SIZE}
    if families["train"] & families["valid"]:
        raise ValueError("Training and validation scenario families overlap")

    dev_questions = {phrase(case["question"]) for case in suite["cases"]}
    seen = set()
    messages = {split: [] for split in SPLIT_SIZE}
    lineage = []
    for row in rows:
        patch = repairs.get(row["id"], {})
        facts = facts_for(row, patch)
        question = patch.get("question", row["question"])
        normalized_question = phrase(question)
        if normalized_question in dev_questions or normalized_question in seen or "DEV2-" in encode(facts):
            raise ValueError(f"Development or supervision overlap in {row['id']}")
        seen.add(normalized_question)
        target = {**row["target"], **{key: patch[key] for key in ("answer", "steps", "sourceIds") if key in patch}}
        ids = [*row["guideIds"], *patch.get("appendGuideIds", [])]
        text = encode(target)
        if (row["releaseId"] != suite["releaseId"] or parse_untrusted_reply(text) is None or target["decision"] != row["decision"]
                or not target["sourceIds"] or not set(target["sourceIds"]) <= set(ids) or not set(ids) <= articles.keys()
                or len(ids) != len(set(ids)) or len(ids) > trial.retrieval.MAX_GUIDES):
            raise ValueError(f"Invalid target contract in {row['id']}")
        snippet = facts.get("approved_snippet")
        if snippet and f"```python\n{snippet}\n```" not in target["answer"]:
            raise ValueError(f"Missing exact approved snippet in {row['id']}")
        if row["id"] in repairs and row["decision"] == "clarify" and (target["answer"].count("?") != 1 or target["steps"]):
            raise ValueError(f"Revised clarification needs one question in {row['id']}")
        guides = [{field: articles[guide][field] for field in ("id", "steps", "constraints")} for guide in ids]
        user = encode({"screen": row["screen"], "question": question, "verifiedFacts": facts, "guides": guides})
        messages[row["split"]].append({"messages": [{"role": "system", "content": trial.SYSTEM},
            {"role": "user", "content": user}, {"role": "assistant", "content": text}]})
        lineage.append({"id": row["id"], "split": row["split"], "family": row["family"], "decision": row["decision"],
                       "targetRewritten": bool(patch), "questionRewritten": question != row["question"], "approvedCode": bool(snippet)})
    for split, data in messages.items():
        trial.write_lines(output / "data" / f"{split}.jsonl", data)
    trial.write_lines(output / "lineage.jsonl", lineage)
    spec = {"rows": SPLIT_SIZE, "sourceRowsSha256": source_digest,
            "correctionsSha256": trial.bench.file_digest(CORRECTIONS), "builderSha256": trial.bench.file_digest(Path(__file__)),
            "guideSha256": suite["knowledgeSha256"], "targetRepairsBySplit": dict(Counter(row["split"] for row in lineage if row["targetRewritten"])),
            "dataSha256": {split: trial.bench.file_digest(output / "data" / f"{split}.jsonl") for split in SPLIT_SIZE}}
    trial.write_once(output / "dataset.json", spec)
    return spec
