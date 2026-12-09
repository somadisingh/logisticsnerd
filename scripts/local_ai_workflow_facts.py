"""Offline fact contract for the audited LogisticsNerd development fixtures."""

from datetime import date, datetime
from decimal import Decimal
import re


FACT_VERSION = "logisticsnerd-workflow-facts-v1"
MAX_EXACT_INTEGER = 2**53 - 1
SHIP = "/shipments.html"
BUY = "/purchasing.html"
BIZ = "/business.html"
LAB = "/shipping-lab.html"


def text_value(value):
    if not isinstance(value, str) or not value or value != value.strip() or len(value) > 4000:
        raise ValueError("expected a nonempty, trimmed string")
    if any(ord(char) < 32 or 127 <= ord(char) < 160 for char in value):
        raise ValueError("control characters are not valid in a fact")
    return value


def count(value):
    if type(value) is not int or not 0 <= value <= MAX_EXACT_INTEGER:
        raise ValueError("expected a nonnegative whole number in the safe integer range")
    return value


def boolean(value):
    if type(value) is not bool:
        raise ValueError("expected true or false")
    return value


def choice(*options):
    def read(value):
        if value not in options:
            raise ValueError(f"expected one of {', '.join(options)}")
        return value

    return read


def day(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("expected YYYY-MM-DD")
    date.fromisoformat(value)
    return value


def local_time(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", value):
        raise ValueError("expected a local date and time with minute precision")
    datetime.fromisoformat(value)
    return value


def clock_time(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{2}:\d{2}", value):
        raise ValueError("expected a local time with minute precision")
    datetime.strptime(value, "%H:%M")
    return value


def currency(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Z]{3}", value):
        raise ValueError("expected an uppercase currency code")
    return value


def amount(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{1,16}(?:\.\d{1,6})?", value):
        raise ValueError("expected a decimal string")
    return value


def texts(value):
    if not isinstance(value, list):
        raise ValueError("expected a list")
    return [text_value(item) for item in value]


def snippet_text(value):
    if not isinstance(value, str) or not value or len(value) > 512:
        raise ValueError("expected a bounded snippet")
    return value


CAP = "available_to_plan_units"
REQUESTED = "requested_units"
REMAINING = "remaining_reserved_units"
PLANNED = "already_on_draft_units"
RESERVATION = "reservation_ref"
PURCHASE = "purchase_order_ref"
SHIPMENT = "shipment_ref"
DELIVERY = "physical_delivery_ref"

RESPONSE = choice("acknowledged", "unknown")
SESSION = choice("original_session", "new_session")
SHIPMENT_STATE = choice("draft", "dispatched", "in_transit", "exception", "delivered")
EVENT_NAMES = ("In transit", "Out for delivery", "Failed delivery", "Exception", "Delivered")

# The input adapter names fixture fields explicitly. Absent keys remain absent,
# explicit null remains unknown, and zero remains a verified quantity.
FIELDS = {
    "purchaseOrder": (PURCHASE, text_value),
    "purchaseLine": ("purchase_line_ref", text_value),
    "deliveryReference": (DELIVERY, text_value),
    "earlierDeliveryReference": ("previous_physical_delivery_ref", text_value),
    "samePhysicalDelivery": ("same_physical_delivery", boolean),
    "browserForm": ("receipt_form_state", choice("original_open", "reopened")),
    "payloadUnchanged": ("original_payload_unchanged", boolean),
    "response": ("write_response", RESPONSE),
    "pageSession": ("page_session", SESSION),
    "pendingKeyRetained": ("request_key_retained", boolean),
    "requestKeyRetained": ("request_key_retained", boolean),
    "readProgressRedrawsForm": ("progress_redraws_form", boolean),
    "workspaceRead": ("workspace_read", choice("failed")),
    "approved": ("purchase_approved", boolean),
    "outstanding": ("current_outstanding_units", count),
    "currentOutstanding": ("current_outstanding_units", count),
    "oldOutstanding": ("prior_outstanding_units", count),
    "progressState": ("progress_state", choice("stale", "current")),
    "laterReceiptReported": ("later_receipt_reported", boolean),
    "quantity": ("received_units", count),
    "receivedQuantity": ("received_units", count),
    "receivedDate": ("received_date", day),
    "location": ("location", text_value),
    "reservationSplitsRequired": ("reservation_splits_required", boolean),
    "duplicateWarning": ("duplicate_warning", boolean),
    "intendedOrder": ("intended_order_ref", text_value),
    "previousOrder": ("previous_order_ref", text_value),
    "loadedOrder": ("loaded_order_ref", text_value),
    "order": ("order_ref", text_value),
    "draft": ("draft_ref", text_value),
    "drafts": ("draft_refs", texts),
    "intendedDraft": ("intended_draft_ref", text_value),
    "displayedDraft": ("displayed_draft_ref", text_value),
    "reservation": (RESERVATION, text_value),
    "selectedReservation": ("selected_reservation_ref", text_value),
    "requested": (REQUESTED, count),
    "visibleAvailableToPlan": ("displayed_available_to_plan_units", count),
    "availableToPlan": (CAP, count),
    "savedLineForReservation": ("reservation_already_on_draft", boolean),
    "switch": ("order_switch", choice("failed", "confirmed")),
    "snapshotState": ("snapshot_state", choice("previous_selection", "stale", "current")),
    "carrier": ("carrier", text_value),
    "carrierNow": ("carrier_now", text_value),
    "carrierLater": ("carrier_later", text_value),
    "dispatchDate": ("dispatch_date", day),
    "savedLinesReady": ("draft_lines_ready", boolean),
    "trackingReference": ("tracking_ref", text_value),
    "labelReference": ("label_ref", text_value),
    "carrierBookingNumber": ("booking_ref", text_value),
    "formStillOpen": ("form_still_open", boolean),
    "showsSavedViewError": ("saved_view_error", boolean),
    "statusMessage": ("status_message", text_value),
    "shipment": (SHIPMENT, text_value),
    "shipmentState": ("shipment_state", SHIPMENT_STATE),
    "originalTrackingReference": ("tracking_ref", text_value),
    "correctedTrackingReferenceReported": ("reported_replacement_tracking_ref", text_value),
    "remainingReserved": (REMAINING, count),
    "alreadyOnDrafts": (PLANNED, count),
    "unitsUnreceived": ("unreceived_units", count),
    "unreceivedUnitsReserved": ("incoming_units_already_reserved", boolean),
    "unitsPhysicallyReceivedButUnreserved": ("received_unreserved_units", count),
    "approvedSnippet": ("approved_snippet", snippet_text),
    "freeStock": ("free_units", count),
    "onHand": ("on_hand_units", count),
    "reserved": ("reserved_units", count),
    "supplier": ("supplier", text_value),
    "item": ("item", text_value),
    "amount": ("quoted_decimal_amount", amount),
    "currency": ("currency", currency),
    "pricedQuantity": ("priced_units", count),
    "availableQuantity": ("offer_capacity_units", count),
    "expectedDate": ("expected_delivery_date", day),
    "expiryLocal": ("quote_expiry_local", local_time),
    "priceBasis": ("price_basis", choice("per_unit", "lot_total", "freight")),
    "lotQuantity": ("lot_units", count),
    "unitTermsConfirmed": ("unit_terms_confirmed", boolean),
    "expiryDate": ("quote_expiry_date", day),
    "expiryLocalTime": ("quote_expiry_local_time", clock_time),
    "previousQuote": ("previous_quote_ref", text_value),
    "quoteListState": ("quote_list_state", choice("stale", "current")),
    "displayedQuoteColumns": ("displayed_quote_columns", texts),
    "displayedPurchaseLineColumns": ("displayed_purchase_line_columns", texts),
    "purchaseOrderState": ("purchase_order_state", choice("draft", "approved")),
    "priceChanged": ("price_changed", boolean),
    "quoteExpired": ("quote_expired", boolean),
    "expiredQuoteAlreadyLinked": ("expired_quote_already_linked", boolean),
    "hasReplaceQuoteVersionControl": ("quote_replacement_control_available", boolean),
    "table": ("custom_table", text_value),
    "rowCount": ("table_row_count", count),
    "fieldType": ("field_type", choice("text")),
    "required": ("required_field", boolean),
    "referencedByShipment": ("referenced_by_shipment", boolean),
    "archived": ("archived", boolean),
    "customerLine": ("customer_line_ref", text_value),
    "allocatedLogicalSupplier": ("allocated_logical_supplier", text_value),
    "selectedLogicalSupplier": ("selected_logical_supplier", text_value),
    "itemMatches": ("item_matches", boolean),
    "unallocatedUnits": ("unallocated_units", count),
    "comparisonPurpose": ("comparison_purpose", choice("goods", "parcel")),
    "provider": ("provider", text_value),
    "mode": ("provider_mode", choice("test")),
    "ratePresent": ("rate_present", boolean),
    "eventDateTimeLocal": ("event_time_local", local_time),
    "eventType": ("event_type", choice(*EVENT_NAMES)),
    "historyState": ("history_state", choice("current", "stale")),
    "eventAlreadyRecorded": ("event_already_recorded", boolean),
    "originalFormOpen": ("form_still_open", boolean),
    "dispatchStockMovementRecorded": ("dispatch_movement_recorded", boolean),
    "carrierEvent": ("stored_carrier_event", choice("delivery_failed")),
}


def normalize_reservations(value):
    if not isinstance(value, list):
        raise ValueError("expected a list of reservations")
    records = []
    refs = set()
    for row in value:
        if not isinstance(row, dict) or row.keys() != {"reservation", "location", "availableToPlan"}:
            raise ValueError("expected a reservation reference, location and cap")
        record = {RESERVATION: text_value(row["reservation"]), "location": text_value(row["location"]),
                  CAP: count(row["availableToPlan"]) if row["availableToPlan"] is not None else None}
        if record[RESERVATION] in refs:
            raise ValueError("duplicate reservation reference")
        refs.add(record[RESERVATION])
        records.append(record)
    return records


def capacity_snippet(cap, request):
    return f"cap = {cap}\nrequested = {request}\nprint(min(cap, requested), max(0, requested - cap))"


def shipment_view_requires_refresh(facts):
    intended_order = facts.get("intended_order_ref")
    return (facts.get("snapshot_state") in {"stale", "previous_selection"} or facts.get("order_switch") == "failed"
            or facts.get("workspace_read") == "failed"
            or (intended_order is not None and facts.get("loaded_order_ref") != intended_order))


def collapsed_capacity(facts):
    # These are the existing read-model quantities. The SQL cap is
    # max(0, remaining after shipped units minus active draft commitments).
    if shipment_view_requires_refresh(facts):
        facts[CAP] = None
        if "approved_snippet" in facts:
            facts["approved_snippet"] = None
        return
    remaining, planned = facts.get(REMAINING), facts.get(PLANNED)
    if remaining is not None and planned is not None:
        expected = max(0, remaining - planned)
        if facts.get(CAP) is not None and facts[CAP] != expected:
            raise ValueError("available-to-plan cap contradicts the reservation totals")
        facts[CAP] = expected
    displayed = facts.get("displayed_available_to_plan_units")
    if facts.get("snapshot_state") == "current" and displayed is not None:
        if facts.get(CAP) is not None and facts[CAP] != displayed:
            raise ValueError("current caps from the read model and displayed row disagree")
        facts[CAP] = displayed
    cap, request = facts.get(CAP), facts.get(REQUESTED)
    if cap is not None and request is not None:
        facts["eligible_units"] = min(cap, request)
        facts["shortfall_units"] = max(0, request - cap)


def normalize_facts(raw):
    if not isinstance(raw, dict):
        raise ValueError("expected a fact object")
    facts = {}
    for label, value in raw.items():
        if label in {"reservations", "orderReservations"}:
            key, read = "reservations", normalize_reservations
        elif label in FIELDS:
            key, read = FIELDS[label]
        else:
            raise ValueError(f"unknown fact field {label}")
        value = None if value is None else read(value)
        if key in facts and facts[key] != value:
            raise ValueError(f"conflicting aliases for {key}")
        facts[key] = value

    collapsed_capacity(facts)
    on_hand, reserved = facts.get("on_hand_units"), facts.get("reserved_units")
    if on_hand is not None and reserved is not None:
        if reserved > on_hand or facts.get("free_units", on_hand - reserved) != on_hand - reserved:
            raise ValueError("free stock contradicts the inventory totals")
        facts["free_units"] = on_hand - reserved

    # Only the fixture's confirmed USD per-unit terms have a checked decimal
    # conversion here. The app ultimately accepts integer minor units.
    unit_terms_verified = "unit_terms_confirmed" not in facts or facts["unit_terms_confirmed"] is True
    if (facts.get("price_basis") == "per_unit" and unit_terms_verified and not shipment_view_requires_refresh(facts)
            and facts.get("quote_list_state") != "stale" and not facts.get("write_response")
            and facts.get("currency") == "USD" and facts.get("quoted_decimal_amount") is not None):
        minor = Decimal(facts["quoted_decimal_amount"]) * 100
        if minor != minor.to_integral_value():
            raise ValueError("fractional USD minor units need confirmed supplier terms")
        facts["unit_price_minor"] = count(int(minor))

    if facts.get("incoming_units_already_reserved") is True and (facts.get("unreceived_units") or 0) > 0:
        raise ValueError("unreceived goods cannot be treated as already reserved")
    if facts.get("saved_view_error") is True and facts.get("write_response") == "unknown":
        raise ValueError("an acknowledged saved-view error conflicts with an unknown response")
    expiry = facts.get("quote_expiry_local")
    if expiry is not None:
        for key, expected in (("quote_expiry_date", expiry[:10]), ("quote_expiry_local_time", expiry[11:])):
            if facts.get(key) is not None and facts[key] != expected:
                raise ValueError("local quote expiry values disagree")
    if facts.get("approved_snippet") is not None:
        cap, requested = facts.get(CAP), facts.get(REQUESTED)
        if cap is None or requested is None or facts["approved_snippet"] != capacity_snippet(cap, requested):
            raise ValueError("approved snippet does not match the checked dry-run template and current quantities")
    return facts
