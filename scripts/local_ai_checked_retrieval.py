"""Offline guide lookup and read-only guidance for recognized workflows."""

from decimal import Decimal
import re

from local_ai_retrieval import Configuration, MAX_GUIDES, MAX_INPUT_BYTES, phrase
from local_ai_workflow_facts import BIZ, BUY, EVENT_NAMES, LAB, SHIP, normalize_facts, shipment_view_requires_refresh
from local_ai_workflow_guard import checked_reply, reply, review_reply


CONFIGURATIONS = ("keyword", "conditional-branching", "workflow-keyword", "verified-guides")

# Each route needs both a compatible snapshot and a recognizable request.
# These patterns cover the named workflows in this offline harness.
INTENTS = {
    "receiving": r"\breceip\w*\b|\breceiv\w*\b|\bdelivery\b|\bpacking slip\b|\bduplicate\b|\bpurchase progress\b",
    "quote": r"\bquotes?\b|\bunit price\b|\bprice changed\b|\bexpired offer\b",
    "sourcing": r"\bcustomer line\b|\ballocate to a customer\b|\bsplit sourcing\b",
    "shipment-plan": r"\bsplit\b|\breserv\w*\b|\bavailable to plan\b|\badd\b.*\bdraft\b|\bdrafts? loaded\b|\bshipment line\b|\blocation rows?\b|\binventory table\b",
    "dispatch": r"\bdispatch\w*\b|\btracking (?:number|reference)\b|\blabels?\b",
    "carrier-history": r"\bcarrier update\b|\bdelivery history\b|\b(?:late|carrier) scan\b|\bexception\b|\bfailed delivery\b",
    "business-field": r"\bfields?\b|\bmandatory\b|\brequired text\b",
    "business-record": r"\barchive\w*\b|\bdelet\w*\b|\bremove\b|\brestore\b",
    "estimate": r"\bcompar\w*\b|\brate\b|\bparcel estimate\b|\blabel\b|\bbooking\b",
}
SCREEN_WORKFLOWS = {
    BUY: ("receiving", "quote", "sourcing"),
    SHIP: ("shipment-plan", "dispatch", "carrier-history"),
    BIZ: ("business-field", "business-record"),
    LAB: ("estimate",),
}
REFERENCE = re.compile(r"\b[a-z][a-z0-9]*(?:-[a-z0-9]+)+\b", re.I)
COMPACT_REFERENCE = re.compile(r"(?<!-)\b[A-Z]{1,5}[0-9]{2,}\b(?!-)", re.I)
NAMED_RECORD = re.compile(r'\b(?:draft|shipment|order|reservation|table|location)\s+(?:named\s+)?["“]([^"”]+)["”]', re.I)
TABLE_TARGET = re.compile(r"\b(?:to|in|on|for) (?:the )?([^.?!]+?) (?:custom )?table\b", re.I)
NUMBER_WORDS = dict(zip("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split(), range(21), strict=True))
QUANTITY = re.compile(rf"\b(?:add|send|ship|reserve|plan|record|receive)\s+(?:the\s+)?([0-9]+|{'|'.join(NUMBER_WORDS)})\b", re.I)
MONEY = re.compile(r"\b(USD|EUR|GBP|CAD|AUD|JPY)\s+([0-9]+(?:\.[0-9]+)?)\b", re.I)
EXPLICIT_DATE = re.compile(r"\b[0-9]{4}-[0-9]{2}-[0-9]{2}\b")
EXPLICIT_TIME = re.compile(r"\b(?:[01][0-9]|2[0-3]):[0-5][0-9]\b")
DISPATCH_REQUEST = re.compile(r"\b(?:how|can|should) (?:do |can |should )?(?:i|we) dispatch\b([^?.!;]*)", re.I)


def record_refs(question):
    tokens = {token for token in REFERENCE.findall(question) if any(c.isdigit() for c in token.split("-", 1)[1])}
    tokens.update(COMPACT_REFERENCE.findall(question))
    tokens.update(NAMED_RECORD.findall(question))
    return {token.casefold() for token in tokens}


def snapshot_refs(workflow, facts):
    keys = {"receiving": ("purchase_order_ref", "purchase_line_ref", "physical_delivery_ref"),
            "quote": ("purchase_order_ref",), "sourcing": ("customer_line_ref",),
            "shipment-plan": ("draft_ref", "intended_draft_ref", "reservation_ref", "selected_reservation_ref"),
            "dispatch": ("tracking_ref", "label_ref", "booking_ref", "reported_replacement_tracking_ref"),
            "carrier-history": ("shipment_ref",), "business-field": ("custom_table",),
            "business-record": ("location",), "estimate": ()}[workflow]
    refs = [facts.get(key) for key in keys]
    if workflow == "shipment-plan":
        refs.append(facts.get("intended_order_ref") or facts.get("loaded_order_ref") or facts.get("order_ref"))
        refs.extend(facts.get("draft_refs") or [])
        refs.extend(row["reservation_ref"] for row in facts.get("reservations") or [])
    if workflow == "dispatch":
        refs.append(facts.get("draft_ref") or facts.get("shipment_ref"))
    return {value.casefold() for value in refs if value}


def snapshot_workflows(screen, facts):
    keys = facts.keys()
    if screen == BUY:
        signals = {"receiving": {"physical_delivery_ref", "purchase_line_ref", "progress_state", "duplicate_warning"},
                   "quote": {"price_basis", "quote_list_state", "purchase_order_state", "quote_expired"},
                   "sourcing": {"customer_line_ref"}}
    elif screen == SHIP:
        signals = {"shipment-plan": {"order_switch", "intended_order_ref", "draft_refs", "carrier_now", "reservations", "free_units"},
                   "dispatch": {"dispatch_date", "carrier", "reported_replacement_tracking_ref", "saved_view_error"},
                   "carrier-history": {"event_type", "stored_carrier_event", "history_state"}}
    elif screen == BIZ:
        signals = {"business-field": {"custom_table", "table_row_count", "required_field"},
                   "business-record": {"location", "referenced_by_shipment", "archived"}}
    else:
        signals = {"estimate": {"comparison_purpose", "provider", "provider_mode", "rate_present"}} if screen == LAB else {}
    return [name for name, markers in signals.items() if keys & markers]


def recognized_workflow(screen, question, facts):
    text = phrase(question)
    requested = [name for name in SCREEN_WORKFLOWS.get(screen, ()) if re.search(INTENTS[name], text)]
    if (requested == ["dispatch", "carrier-history"] and facts.get("dispatch_movement_recorded") is True
            and re.search(r"\b(?:stock|inventory|reverse)\b", text)):
        requested = ["carrier-history"]
    compatible = snapshot_workflows(screen, facts)
    if len(requested) != 1 or requested != compatible:
        return None, "workflow_not_confirmed"
    workflow = requested[0]
    if record_refs(question) - snapshot_refs(workflow, facts):
        return None, "record_not_confirmed"
    if workflow == "business-field":
        table = phrase(facts.get("custom_table") or "")
        targets = {phrase(target) for target in TABLE_TARGET.findall(question)}
        if targets - {table, "this", "current", "selected", "existing"}:
            return None, "record_not_confirmed"
    if workflow == "business-record":
        location = phrase(facts.get("location") or "")
        if location and f" {location} " not in f" {text} " and not re.search(r"\b(?:this|current|selected) (?:location|record)\b", text):
            return None, "record_not_confirmed"
        if re.search(r"\brestore\b", text):
            return None, "action_not_confirmed"
    return workflow, None


def conflicting_values(workflow, question, facts):
    quantity_key = {"shipment-plan": "requested_units", "receiving": "received_units"}.get(workflow)
    if quantity_key and facts.get(quantity_key) is not None:
        quantities = {(value.lstrip("0") or "0") if value.isdigit() else str(NUMBER_WORDS[value.casefold()])
                      for value in QUANTITY.findall(question)}
        if quantities - {str(facts[quantity_key])}:
            return True
    if workflow == "quote" and facts.get("quoted_decimal_amount") and facts.get("currency"):
        amount = (facts["currency"], Decimal(facts["quoted_decimal_amount"]))
        if any((currency.upper(), Decimal(value)) != amount for currency, value in MONEY.findall(question)):
            return True
        if re.search(r"\b(?:is|was) (?:a |the )?(?:freight|transport|shipping) (?:charge|fee|cost)\b",
                     phrase(question)) and facts.get("price_basis") != "freight":
            return True
    if workflow == "dispatch" and facts.get("dispatch_date"):
        return bool(set(EXPLICIT_DATE.findall(question)) - {facts["dispatch_date"]})
    if workflow == "carrier-history":
        event = facts.get("event_type")
        if event and any(f" {phrase(name)} " in f" {phrase(question)} " for name in EVENT_NAMES if name != event):
            return True
        if timestamp := facts.get("event_time_local"):
            return bool(set(EXPLICIT_DATE.findall(question)) - {timestamp[:10]} or set(EXPLICIT_TIME.findall(question)) - {timestamp[11:16]})
    return False


def explicit_hold(question):
    text = phrase(question)
    return bool(re.search(r"\b(?:only|just) explain\b|\bpreview only\b"
                          r"|\b(?:do not|don t|dont|never)\b.{0,32}\b(?:save|record|dispatch|add|submit|send|retry|archive|delete)\b"
                          r"|\bwithout\b.{0,36}\b(?:submitting|saving|dispatching|sending|posting|booking|inventory changes|moving stock)\b", text))


def other_action(question):
    return bool(re.search(r"\b(?:cancel|void|email|e mail|export|print|edit|amend|undo|correction)\b", phrase(question)))


def requested_procedure(workflow, question, facts):
    text = phrase(question)
    if workflow == "shipment-plan" and facts.get("carrier_now"):
        return bool(re.search(r"\bsplit\b|\btwo carriers\b|\bnow\b.*\blater\b", text))
    if workflow == "dispatch":
        if re.search(r"\b(?:today|tomorrow|tonight|next week|instead)\b", text):
            return False
        if request := DISPATCH_REQUEST.search(question):
            target = phrase(request[1])
            current = {"", "it", "this", "this shipment", "this draft", "the shipment", "the draft", "the selected draft", "the selected shipment"}
            record = facts.get("draft_ref") or facts.get("shipment_ref")
            return target in current or bool(record and target == phrase(record))
        return bool(re.search(r"\bdispatch form$|\b(?:which|what) (?:inputs?|fields?)\b.*\bdispatch$", text))
    actions = {"receiving": r"\b(?:record|receive|enter|put)\b", "quote": r"\b(?:enter|record|save|fill|field|goes in)\b",
               "shipment-plan": r"\b(?:add|choose|plan)\b",
               "carrier-history": r"\b(?:add|record|log|save)\b", "business-field": r"\b(?:add|create|make)\b"}
    return workflow not in actions or bool(re.search(actions[workflow], text))


def query_hints(workflow, facts):
    if workflow == "receiving":
        if facts.get("write_response") or facts.get("duplicate_warning"):
            return "retry delivery purchase progress duplicate delivery reference"
        return "purchase progress record delivery and reservations physical quantity received"
    if workflow == "shipment-plan":
        if facts.get("carrier_now"):
            return "split shipment two carriers available to plan dispatch shipment"
        if facts.get("free_units"):
            return "reserve free stock add shipment line"
        return "add shipment line available to plan" + (" refresh failed" if shipment_view_requires_refresh(facts) else "")
    if workflow == "dispatch":
        return "dispatch shipment tracking reference label reference" + (" retry dispatch refresh failed" if facts.get("write_response") else "")
    if workflow == "carrier-history":
        return "record carrier update delivery history dispatch shipment" + (" refresh failed" if facts.get("write_response") or facts.get("history_state") == "stale" else "")
    if workflow == "quote":
        return "supplier quote unit price quote expiry approve purchase" + (" parcel estimate" if facts.get("price_basis") is None or facts.get("price_basis") == "freight" else "")
    return {"sourcing": "allocate to a customer split sourcing prepared demo", "business-field": "add a field required field custom table",
            "business-record": "archive related record delete blocked", "estimate": "shipping lab parcel estimate which page buy a label"}[workflow]


def fallback(reason, state=None):
    if reason == "invalid_snapshot":
        return reply("refresh", "Reload the workspace and confirm the current values before proceeding.")
    if state and (state.get("write_response") or state.get("saved_view_error") or shipment_view_requires_refresh(state)):
        return reply("refresh", "Confirm the current workspace and reconcile the original request before any further submission.")
    messages = {"record_not_confirmed": "Which current record should I use? The record mentioned in the request is outside this verified view.",
                "workflow_not_confirmed": "Which operation do you need help with on this screen? I need the matching workspace details to guide the next step.",
                "value_not_confirmed": "Which quantity, amount or date should I use? Confirm the new value in the workspace before proceeding.",
                "action_not_confirmed": "Which action do you want to take on this record? I need that before suggesting steps."}
    return reply("clarify", messages[reason])


def assist(index, screen, question, snapshot, configuration):
    if configuration not in CONFIGURATIONS:
        raise ValueError(f"Unknown retrieval configuration: {configuration}")
    if not isinstance(question, str) or not question.strip() or len(question.encode()) > MAX_INPUT_BYTES:
        return {"policy": "workflow_not_confirmed", "workflow": None, "searchIds": [], "dependencyIds": [],
                "articleIds": [], "missingDependencies": [], "rendered": fallback("workflow_not_confirmed")}
    try:
        facts = normalize_facts(snapshot)
    except ValueError:
        return {"policy": "invalid_snapshot", "workflow": None, "searchIds": [], "dependencyIds": [],
                "articleIds": [], "missingDependencies": [], "rendered": fallback("invalid_snapshot")}
    workflow, blocked = recognized_workflow(screen, question, facts)
    candidate = checked_reply(screen, question, facts) if not blocked else None
    if candidate and conflicting_values(workflow, question, facts):
        blocked = "value_not_confirmed"
    elif candidate and (explicit_hold(question) or candidate["decision"] in {"guide", "refresh"} and other_action(question)
                        or candidate["decision"] == "guide" and not requested_procedure(workflow, question, facts)):
        blocked = "action_not_confirmed"
    query = question
    if workflow and configuration in ("workflow-keyword", "verified-guides"):
        query = f"{query_hints(workflow, facts)} {question}"
    routing = "conditional-branching" if configuration == "conditional-branching" else "linear"
    ranking = index.retrieve({"route": screen, "question": query}, Configuration(routing, "keyword", True))
    search_ids = ranking["articleIds"]
    if blocked:
        return {"policy": blocked, "workflow": None, "searchIds": search_ids, "dependencyIds": [],
                "articleIds": search_ids, "missingDependencies": [], "rendered": fallback(blocked, facts)}

    # These IDs come from the template's evidence requirements. The active
    # index supplies the pinned guide records; evaluation labels are never used.
    required = candidate["sourceIds"]
    dependencies = [name for name in required if name in index.articles] if configuration == "verified-guides" else []
    selected = list(dict.fromkeys([*dependencies, *search_ids]))[:MAX_GUIDES]
    result = review_reply(screen, question, facts, selected, None)
    rendered = result["rendered"]
    if result["guardPolicy"] == "verified_workflow" and "shipping.split-and-carriers" in rendered["sourceIds"]:
        first, later, dispatch = rendered["steps"]
        rendered = {**rendered, "steps": [first, f"{later} Confirm the outstanding quantity and the new reservation cap before adding any units.", dispatch]}
    return {"policy": result["guardPolicy"], "workflow": workflow, "searchIds": search_ids, "dependencyIds": dependencies,
            "articleIds": selected, "missingDependencies": [name for name in required if name not in selected], "rendered": rendered}
