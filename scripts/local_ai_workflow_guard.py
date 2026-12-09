"""Read-only rendering for verified LogisticsNerd workflow facts."""

import json
import re

from local_ai_retrieval import parse_reply
from local_ai_workflow_facts import (
    BIZ, BUY, CAP, DELIVERY, LAB, PURCHASE, REQUESTED, RESERVATION, SHIP, SHIPMENT,
    shipment_view_requires_refresh,
)


def reply(decision, answer, *steps, sources=()):
    return {"decision": decision, "answer": answer, "steps": list(steps), "sourceIds": list(sources)}


def known(facts, *keys):
    return all(facts.get(key) is not None for key in keys)


def missing(answer="Which order, shipment or purchase record should I use? I need verified workflow facts to give the next step."):
    return reply("clarify", answer)


def receipt(f):
    po, line, reference = f.get(PURCHASE), f.get("purchase_line_ref"), f.get(DELIVERY)
    progress = (f"Open Purchase progress, select {po} and choose Read progress."
                if po else "Identify the correct purchase order before checking Purchase progress.")
    totals = "The totals cannot identify an individual physical delivery."
    recovery_sources = ("receiving.retry", "purchasing.progress")
    if f.get("duplicate_warning"):
        return reply("unsupported", f"Keep {reference or 'the original delivery reference'} for the same goods. Use a new reference for a distinct physical delivery.",
                     progress, f"{totals} Reconcile the exact receipt and stop before any new submission if it remains unresolved.", sources=recovery_sources)
    if f.get("write_response") == "acknowledged":
        answer = "Purchasing acknowledged the receipt. Reconcile the saved result before any new submission."
        if f.get("workspace_read") == "failed":
            answer = "Purchasing acknowledged the receipt before the workspace read failed. Refresh Purchasing to recover the view."
        key_note = (" The original pending key is no longer retained."
                    if f.get("request_key_retained") is False else "")
        return reply("refresh", answer + key_note, progress,
                     f"Keep {reference or 'the original reference'} and verify the saved result. Avoid resubmitting this same delivery.", sources=recovery_sources)
    if f.get("write_response") == "unknown":
        if f.get("same_physical_delivery") is False:
            return reply("refresh", "Reconcile the outstanding receipt request before recording a different physical delivery. A distinct delivery requires its own verified reference.",
                         progress, totals, sources=recovery_sources)
        saved = f"Preserve {reference or 'the original delivery reference'} and the exact receipt inputs."
        matching = (reference and f.get("page_session") == "original_session"
                    and f.get("receipt_form_state") == "original_open" and f.get("request_key_retained") is True
                    and f.get("original_payload_unchanged") is True and f.get("same_physical_delivery") is True)
        if matching:
            redraw = " Reading progress can redraw the form." if f.get("progress_redraws_form") else ""
            return reply("refresh", saved + redraw, progress, f"{totals} Reconcile the original receipt before any retry.",
                         "If a matching retry is appropriate, restore the exact original inputs in this page session to reuse its retained key.",
                         sources=recovery_sources)
        lost = (" The reopened page cannot use the original in-memory request key."
                if f.get("page_session") == "new_session" else "")
        return reply("refresh", saved + lost, progress, f"{totals} Leave the receipt unsubmitted until the original outcome is reconciled.",
                     sources=recovery_sources)
    if f.get("progress_state") == "stale" or f.get("workspace_read") == "failed":
        prior, quantity = f.get("prior_outstanding_units"), f.get("received_units")
        answer = "Use current outstanding quantities before entering this delivery. A later receipt can change the previous count."
        if prior is not None and quantity is not None:
            answer = f"The old outstanding count of {prior} cannot establish whether the {quantity} received units fit."
        return reply("refresh", answer, progress,
                     f"Verify the current outstanding limit for {line or 'the approved purchase line'} before entering the delivery.",
                     "Leave the new receipt unsubmitted if the current limit is unavailable.",
                     sources=("purchasing.progress", "receiving.record-delivery"))
    if not reference:
        return reply("clarify", f"What is the supplier or carrier document reference for these physical goods? "
                     f"{line or 'The purchase line'} identifies the purchase line. Get the actual delivery reference before recording a receipt.",
                     sources=("receiving.record-delivery", "receiving.retry"))
    if f.get("same_physical_delivery") is not False:
        return reply("clarify", "Is this a distinct physical delivery with its own verified reference? Confirm its identity before recording it.",
                     sources=recovery_sources)
    if reference == f.get("previous_physical_delivery_ref"):
        return reply("clarify", "What is the distinct delivery's actual document reference? Check the paperwork before recording it.",
                     sources=recovery_sources)
    needed = ("purchase_line_ref", "received_units", "current_outstanding_units", "received_date", "location")
    if not known(f, *needed) or not f.get("purchase_approved") or f.get("reservation_splits_required") is not False:
        return missing("Can you confirm the approved purchase line, current outstanding limit, received date, location and any reservation splits before recording this delivery?")
    quantity = f["received_units"]
    if not 0 < quantity <= f["current_outstanding_units"]:
        return reply("unsupported", f"The approved line {line} cannot receive the stated {quantity} within its current outstanding limit.",
                     progress, "Check the physical quantity and the correct approved line before submitting.", sources=recovery_sources)
    return reply("guide", f"Record one physical portion of {quantity} under {reference} for this distinct delivery.",
                 f"In Receive a whole delivery, enter {reference} and {f['received_date']}.",
                 f"Select approved line {line} and {f['location']}. Enter physical quantity {quantity}, within the {f['current_outstanding_units']} outstanding.",
                 "Leave Reservation splits empty and select Record delivery and reservations once. Check Purchase progress afterward.",
                 sources=("receiving.record-delivery",))


def shipment_selection(f):
    intended, loaded = f.get("intended_order_ref"), f.get("loaded_order_ref")
    read_cap = "Read the current reservation and Available to plan before deciding how many fit."
    sources = ("shipping.refresh-retry", "shipping.plan-quantity")
    if f.get("order_switch") == "failed" or (intended and loaded and intended != loaded):
        if f.get("order_switch") == "failed" and loaded:
            answer = f"The failed switch left {loaded} displayed."
        else:
            answer = "The loaded order differs from the intended order."
        return reply("refresh", answer, f"Reselect {intended or 'the intended order'} and confirm that it loads.", read_cap, sources=sources)
    if f.get("snapshot_state") != "current" or f.get("workspace_read") == "failed" or not intended or loaded != intended:
        return reply("refresh", f"Confirm the intended order and refresh {loaded or 'the Shipping view'} before using its quantities.",
                     read_cap, sources=sources)
    if len(f.get("draft_refs") or []) > 1 and f.get("intended_draft_ref") is None:
        return choose_draft(f)
    if f.get("intended_draft_ref") and f.get("draft_ref") != f["intended_draft_ref"]:
        return reply("clarify", f"Confirm the intended draft {f['intended_draft_ref']} before adding the line. The displayed draft differs.",
                     sources=("shipping.create-draft",))
    if f.get("shipment_state") not in (None, "draft"):
        return reply("unsupported", "Choose an eligible draft before adding a shipment line. A dispatched shipment no longer accepts draft lines.",
                     sources=("shipping.create-draft",))
    if not known(f, "draft_ref", RESERVATION, CAP, REQUESTED):
        return missing("Which draft and reservation should be used, and what is the current Available to plan?")
    if f.get("reservation_already_on_draft") is not False:
        return missing("Does this draft already have a saved line for the reservation? Check before adding another line.")
    count, cap = f[REQUESTED], f[CAP]
    if not 0 < count <= cap:
        return reply("guide", f"{f[RESERVATION]} has a current cap of {cap}. Of the requested {count}, {f['eligible_units']} fit and {f['shortfall_units']} are short.",
                     "Use a positive eligible quantity only after confirming the chosen draft and reservation.", sources=("shipping.plan-quantity",))
    return reply("guide", f"The requested {count} fit the current cap of {cap} on {f[RESERVATION]} for {intended}.",
                 f"Select {f['draft_ref']}, use Add reserved items, choose {f[RESERVATION]}, enter {count} and select Add shipment line.",
                 "Verify the new draft line. Adding it to a draft leaves inventory unchanged.",
                 sources=("shipping.create-draft", "shipping.plan-quantity"))


def choose_draft(f):
    choices = f.get("draft_refs") or []
    options = " or ".join(choices)
    quantity = f.get(REQUESTED)
    if len(choices) < 2 or quantity is None:
        return missing("Which draft should receive these units?")
    display = f.get("displayed_draft_ref")
    context = f" {display} is shown on screen. Confirm the intended draft before adding the line." if display else ""
    return reply("clarify", f"Which draft should receive the {quantity} units, {options}?{context}", sources=("shipping.create-draft",))


def dispatch(f, question):
    recovery = ("shipping.refresh-retry",)
    draft = f.get("draft_ref")
    tracking = f.get("tracking_ref")
    if f.get("reported_replacement_tracking_ref") is not None:
        return reply("unsupported", f"Shipping fixes the dispatch details for {f.get(SHIPMENT) or 'a dispatched shipment'}. "
                     "A carrier update records an event and leaves the tracking field fixed.",
                     "Ask the responsible operator how to handle the external correction.",
                     sources=("shipping.dispatch", "shipping.capability-limits", "shipping.delivery-events"))
    if f.get("write_response") is not None or f.get("workspace_read") == "failed" or f.get("saved_view_error") is True:
        acknowledged = f.get("write_response") == "acknowledged" or f.get("saved_view_error") is True
        answer = ("Shipping acknowledged the dispatch before the view failed." if acknowledged
                  else "The dispatch outcome is unresolved.")
        step = (f"Refresh and check {draft or 'the shipment'} status, the movement trace and the resulting availability before deciding on another action.")
        preserve = f"Preserve {tracking or 'the original carrier reference'} and the original inputs."
        same_input = "original_payload_unchanged" not in f or f["original_payload_unchanged"] is True
        if (f.get("form_still_open") is True and f.get("request_key_retained") is True and same_input
                and f.get("page_session") != "new_session"):
            preserve += " The open page retains the request key for a matching retry if needed."
        else:
            preserve += " Resolve the original result before considering a new submission."
        return reply("refresh", answer, step, preserve,
                     sources=recovery if acknowledged else (*recovery, "shipping.dispatch"))

    if re.search(r"\b(buy|print|generate|purchase)\b.{0,32}\blabel\b", question, re.IGNORECASE):
        return reply("unsupported", "Shipping records an existing carrier reference. Arrange the label through the carrier.",
                     f"Enter the real label reference on {draft or 'the verified shipment draft'} once you receive it.",
                     sources=("shipping.capability-limits", "shipping.dispatch"))
    label = f.get("label_ref")
    if not (tracking or label):
        carrier = f.get("carrier") or "the carrier"
        booking = f.get("booking_ref")
        note = f" {booking} is a booking number with no verified tracking or label role." if booking else ""
        return reply("clarify", f"What existing tracking or label reference did {carrier} provide for {draft or 'this draft'}? Either works.{note}",
                     "Obtain one verified reference before using Dispatch shipment.",
                     sources=("shipping.dispatch", "shipping.capability-limits"))
    if f.get("draft_lines_ready") is not True or not known(f, "draft_ref", "carrier", "dispatch_date"):
        return missing("Can you confirm the draft, its saved lines, the carrier and the dispatch date before dispatching?")
    if f.get("shipment_state") not in (None, "draft"):
        return reply("unsupported", "Dispatch requires a shipment draft. Review the current shipment status before taking another action.",
                     sources=("shipping.dispatch",))
    field, reference = ("Tracking reference", tracking) if tracking else ("Label reference", label)
    return reply("guide", f"{reference} is sufficient as the {field.lower()} on {draft}.",
                 f"Open {draft} and review its lines and dispatch impact.",
                 f"Enter {f['carrier']} as Carrier, {f['dispatch_date']} as Dispatch date, and {reference} as {field}.",
                 "Select Dispatch shipment once and verify the resulting status or stock movement.", sources=("shipping.dispatch",))


def capacity(f):
    if shipment_view_requires_refresh(f):
        return reply("refresh", "Confirm the intended order and read the current reservation cap before planning shipment quantities.",
                     sources=("shipping.refresh-retry", "shipping.plan-quantity"))
    if "free_units" in f and f.get("reservations") == []:
        count = f.get("free_units")
        value = f"The {count} free units are warehouse stock." if count is not None else "Warehouse free stock is separate from reserved stock."
        return reply("unsupported", f"{value} The Shipping inventory table has no action to add free stock as a shipment line. "
                     f"Shipping needs an eligible reservation for {f.get('order_ref') or 'the customer order'}.",
                     "Use the order-linked reservation when recording an actual receipt, or the separate authorized reservation workflow for stock already on hand.",
                     sources=("shipping.create-draft", "stock.reserve-release-api"))
    if f.get("reservations") and f.get("selected_reservation_ref") is None:
        options = " or ".join(f"{r['location']} ({r[RESERVATION]})" for r in f["reservations"])
        quantity = f.get(REQUESTED)
        requested = f"the {quantity} units" if quantity is not None else "these units"
        return reply("clarify", f"Which reservation should supply {requested}, {options}? Compare {requested} with that selected row's verified cap alone.",
                     "This case has no approved snippet for the unresolved choice.",
                     sources=("shipping.plan-quantity", "shipping.create-draft"))
    if f.get("selected_reservation_ref") and f.get(RESERVATION) != f["selected_reservation_ref"]:
        return reply("clarify", f"Which reservation is intended? The selected {f['selected_reservation_ref']} differs from the quantity's verified reservation.",
                     sources=("shipping.plan-quantity", "shipping.create-draft"))
    needed = (CAP, REQUESTED, "eligible_units", "shortfall_units", "order_ref", RESERVATION,
              "carrier_now", "carrier_later", "unreceived_units")
    if not known(f, *needed):
        return missing("Which order, eligible reservation quantities, and carriers should the split use? Confirm the current availability before planning it.")
    now = f["eligible_units"]
    already = f.get("already_on_draft_units")
    commitments = ("existing draft commitments" if already is None else f"the {already} units already on drafts")
    answer = f"Of the {f[REQUESTED]} requested, {now} fit now and {f['shortfall_units']} are short. The cap already accounts for {commitments}."
    if f.get("approved_snippet"):
        answer += f"\n\n```python\n{f['approved_snippet']}\n```"
    first = (f"Under {f['order_ref']}, create a draft for {f['carrier_now']} and add {now} units from {f[RESERVATION]}."
             if now else "There is no eligible quantity for the first draft now. Leave it unsubmitted until a positive quantity is verified.")
    return reply("guide", answer, first,
                 f"Wait for the {f['unreceived_units']} inbound units to be physically received and reserved before creating a separate draft for {f['carrier_later']}.",
                 "Enter each dispatch's own carrier, dispatch date, and existing tracking or label reference. Dispatch once per ready draft and verify its status or movement.",
                 sources=("shipping.split-and-carriers", "shipping.plan-quantity", "shipping.dispatch"))


def quote(f):
    po = f.get(PURCHASE)
    if f.get("quote_list_state") == "stale" or f.get("write_response") or f.get("workspace_read") == "failed":
        return reply("refresh", f"Refresh Purchasing and check whether the new quote version exists before acting on {po or 'the purchase draft'}.",
                     "The visible lists omit both the saved line's quote linkage and the expiry. Verify both through an authorized source before approval and stop if either is unconfirmed.",
                     sources=("purchasing.quote", "purchasing.approve"))
    if f.get("purchase_order_state") == "approved":
        return reply("unsupported", "Approval freezes the purchase terms and allocations in this workspace.",
                     "Record changed supplier terms in a new quote version for an eligible future purchase.",
                     sources=("purchasing.approve", "purchasing.quote"))
    if f.get("quote_expired"):
        return reply("unsupported", f"The expired quote blocks approval of {po or 'the purchase draft'}.",
                     "Obtain current supplier terms and save a new eligible quote version.",
                     "Use an eligible draft and line linked to the new version. Saving a quote version leaves the existing line's linkage unchanged. Review the correct line, allocations and terms before approval.",
                     sources=("purchasing.approve", "purchasing.quote"))
    if f.get("quote_expiry_date") and not f.get("quote_expiry_local_time"):
        return reply("clarify", f"What supplier-confirmed time on {f['quote_expiry_date']} does the quote expire? Quote expiry needs both date and time.",
                     sources=("purchasing.quote", "purchasing.approve"))
    basis = f.get("price_basis")
    quoted = " ".join(f[name] for name in ("currency", "quoted_decimal_amount") if f.get(name)) or "this amount"
    if basis is None:
        return reply("clarify", f"Is {quoted} the supplier price per unit, the total for a goods lot, or a freight charge? Confirm the basis before entering Unit price.",
                     sources=("purchasing.quote", "lab.compare-parcel"))
    if basis == "lot_total":
        return reply("clarify", "Did the supplier confirm a per-unit price, or confirm that the lot may be divided and specify the quantity? The browser quote form records unit-price terms.",
                     sources=("purchasing.quote", "purchasing.draft-and-line"))
    if basis == "freight":
        return reply("guide", f"{quoted} is a freight charge. The supplier quote's Unit price field needs the actual item unit price.",
                     "Use Shipping Lab if you want to compare parcel estimates. Its estimates do not commit a carrier to a price.",
                     sources=("purchasing.quote", "lab.compare-parcel"))
    if "unit_terms_confirmed" in f and f["unit_terms_confirmed"] is not True:
        return reply("clarify", "What unit price did the supplier confirm? Verify the per-unit terms before entering or saving a quote.",
                     sources=("purchasing.quote",))
    if not known(f, "unit_price_minor", "supplier", "item", "priced_units", "offer_capacity_units",
                 "expected_delivery_date", "quote_expiry_local") or not f["priced_units"] or not f["offer_capacity_units"]:
        return missing("Can you confirm the supported per-unit amount in minor units, the quote quantities, delivery date and exact expiry before saving the terms?")
    return reply("guide", f"Enter {f['unit_price_minor']} {f['currency']} minor units as Unit price for {f['supplier']}'s {f['item']}.",
                 f"In Record a supplier quote, select {f['supplier']} and {f['item']}. Enter {f['priced_units']} priced and {f['offer_capacity_units']} available.",
                 f"Enter {f['expected_delivery_date']} as Expected delivery date and {f['quote_expiry_local']} local time as Quote expiry.",
                 "Select Save quote version to preserve the confirmed terms.", sources=("purchasing.quote",))


def records(f):
    if f.get("referenced_by_shipment") and f.get("location"):
        return reply("unsupported", f"A referenced location is protected from hard deletion. Archive {f['location']} to hide it from new choices and retain the shipment history.",
                     sources=("business.records",))
    if f.get("required_field") is True and known(f, "table_row_count", "custom_table", "field_type"):
        if f["table_row_count"] > 0:
            return reply("unsupported", "Adding a required field is rejected on a populated table.",
                         f"In {f['custom_table']}, use Add a field to add an optional {f['field_type']} field.", sources=("business.fields",))
        return reply("guide", f"The empty {f['custom_table']} table supports a required {f['field_type']} field.",
                     f"Open Add a field, enter the label, choose {f['field_type']}, mark it required and save.", sources=("business.fields",))
    return missing("Which Business table and field or record should I use?")


def sourcing(f, question):
    if not known(f, "customer_line_ref", "allocated_logical_supplier", "selected_logical_supplier"):
        return missing("Which customer line and supplier allocations are shown?")
    if f.get("item_matches") is not True or f["allocated_logical_supplier"] == f["selected_logical_supplier"]:
        return missing("Confirm the draft item's match and the line's current logical supplier allocation before diagnosing the filter.")
    route = "unsupported" if re.search(r"\b(force|bypass|override)\b", question, re.IGNORECASE) else "guide"
    return reply(route, f"The browser filters {f['customer_line_ref']} for {f['selected_logical_supplier']} because "
                 f"{f['allocated_logical_supplier']} already has an allocation. This picklist has no force-add control.",
                 "The backend can represent split sourcing. The prepared Order workflow demonstrates it with fictional records and leaves the persistent allocation untouched.",
                 sources=("purchasing.allocate", "workflow.prepared-demo"))


def estimate(f):
    if f.get("provider_mode") == "test" and f.get("rate_present"):
        return reply("unsupported", "Shipping Lab shows test estimates. It cannot take label payment or book the carrier.",
                     "Arrange service externally and enter the resulting verified reference in Shipping.",
                     sources=("lab.compare-parcel", "shipping.capability-limits"))
    return reply("clarify", "Are you comparing supplier offers for an item or carrier estimates for a parcel? Use Supplier comparison for the former and Shipping Lab for the latter.",
                 sources=("workspace.choose-surface", "lab.compare-parcel"))


def carrier_event(f):
    shipment = f.get(SHIPMENT) or "the shipment"
    effect = "Carrier events leave inventory unchanged. Delivered remains final once recorded."
    if f.get("dispatch_movement_recorded"):
        return reply("unsupported", "Record a carrier update logs delivery history. The original dispatch movement remains recorded and adding an event cannot return stock.",
                     sources=("shipping.delivery-events", "shipping.dispatch"))
    if f.get("write_response") == "acknowledged":
        return reply("refresh", f"The carrier update was acknowledged. Refresh {shipment} and verify Delivery history and status. {effect}",
                     "Leave the acknowledged event in place while the view reloads.",
                     sources=("shipping.refresh-retry", "shipping.delivery-events"))
    if f.get("write_response") == "unknown" or f.get("history_state") == "stale" or f.get("workspace_read") == "failed":
        event = f.get("event_type") or "the event"
        time = f.get("event_time_local")
        when = f" at {time}" if time else ""
        return reply("refresh", f"Refresh {shipment} and inspect Delivery history for {event}{when} before deciding whether to save another event. {effect}",
                     "Preserve the original inputs. A matching retry requires the original request identity and unchanged details.",
                     sources=("shipping.refresh-retry", "shipping.delivery-events"))
    if f.get("event_already_recorded") is True:
        return reply("guide", f"The event is already in {shipment}'s Delivery history. {effect}", sources=("shipping.delivery-events",))
    if not f.get("event_type"):
        return reply("clarify", f"Which event does the carrier's scan report for {shipment}? {effect}", sources=("shipping.delivery-events",))
    if not f.get("event_time_local"):
        return reply("clarify", f"What is the actual date and time of the {f['event_type']} event for {shipment}? {effect}",
                     sources=("shipping.delivery-events",))
    if not known(f, SHIPMENT, "shipment_state") or f.get("history_state") != "current":
        return missing("Confirm the current shipment, its status and Delivery history before recording the event.")
    if f["shipment_state"] == "draft":
        return reply("unsupported", "Carrier events apply after dispatch. Check the draft and its prerequisites before dispatching.",
                     sources=("shipping.delivery-events",))
    return reply("guide", effect, f"Open Record a carrier update for {shipment} and choose {f['event_type']}.",
                 f"Enter {f['event_time_local']} local time and add any supplied optional details.",
                 "Select Save carrier update once and verify Delivery history and shipment status.", sources=("shipping.delivery-events",))


def checked_reply(screen, question, facts):
    if screen == BUY:
        if "customer_line_ref" in facts:
            return sourcing(facts, question)
        if {DELIVERY, "purchase_line_ref", "progress_state", "duplicate_warning"} & facts.keys():
            return receipt(facts)
        if {"price_basis", "quote_list_state", "purchase_order_state", "quote_expired"} & facts.keys():
            return quote(facts)
    if screen == SHIP:
        if {"order_switch", "intended_order_ref"} & facts.keys():
            return shipment_selection(facts)
        if (facts.get("snapshot_state") in {"stale", "previous_selection"}
                or (facts.get("workspace_read") == "failed" and not facts.get("write_response"))):
            return reply("refresh", "Refresh Shipping and confirm the current order and shipment before using the displayed details.",
                         sources=("shipping.refresh-retry",))
        if "draft_refs" in facts:
            return choose_draft(facts)
        if {"event_type", "stored_carrier_event", "history_state"} & facts.keys():
            return carrier_event(facts)
        if {"carrier_now", "reservations", "free_units"} & facts.keys():
            return capacity(facts)
        if {"draft_ref", "reported_replacement_tracking_ref"} & facts.keys():
            return dispatch(facts, question)
    if screen == BIZ:
        return records(facts)
    if screen == LAB:
        return estimate(facts)
    return missing()


def parse_untrusted_reply(raw):
    if not isinstance(raw, str) or len(raw) > 32_768:
        return None

    def unique_object(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("duplicate JSON field")
        return fields

    try:
        json.loads(raw, object_pairs_hook=unique_object)
        return parse_reply(raw)
    except (ValueError, RecursionError):
        return None


def review_reply(screen, question, facts, supplied_ids, raw):
    parsed = parse_untrusted_reply(raw)
    checked = checked_reply(screen, question, facts)
    sources = set(supplied_ids)
    uncertain = bool(facts.get("write_response") or facts.get("saved_view_error"))
    if checked["decision"] in {"guide", "clarify"} and (shipment_view_requires_refresh(facts) or uncertain):
        checked = reply("refresh", "Read the current workspace and reconcile any pending or acknowledged action before following further steps.")
        policy = "state_requires_reconciliation"
    elif set(checked["sourceIds"]) <= sources:
        policy = "verified_workflow" if checked["sourceIds"] else "insufficient_facts_fallback"
    else:
        policy = "missing_guide_evidence"
    if policy == "missing_guide_evidence":
        if checked["decision"] == "refresh":
            checked = reply("refresh", "Check the current workspace and reconcile any uncertain action before proceeding. Supporting instructions are unavailable for a more specific next step.")
        else:
            checked = missing("Which verified guide or workspace details can you provide? I need the supporting instructions before advising the next action.")
    return {"raw": raw, "rawSchemaValid": parsed is not None,
            "rawCitationsInContext": parsed is not None and set(parsed["sourceIds"]) <= sources,
            "guardPolicy": policy, "rendered": checked}
