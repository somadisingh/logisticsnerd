"""Inbound purchases report: approved purchase lines still to arrive.

Pure stdlib classification over rows the purchasing module reads from
approved purchase orders, their quote expected dates and receipt totals.
Quantities stay whole units; no money is prorated across partial receipts,
so supplier/currency summaries carry quantities and line counts only.
"""
from __future__ import annotations

from datetime import date


def _day(value, label):
    if isinstance(value, str):
        try:
            value = date.fromisoformat(value)
        except ValueError:
            raise ValueError(f"{label} must be an ISO calendar date") from None
    if type(value) is not date:
        raise ValueError(f"{label} must be a calendar date")
    return value


def _quantity(value, label, *, positive=False):
    if type(value) is not int or value < (1 if positive else 0):
        raise ValueError(f"{label} must be {'positive' if positive else 'nonnegative'} whole units")
    return value


def build_inbound_report(rows, *, as_of, due_within_days=14):
    """Classify outstanding approved purchase lines against their expected date.

    A line expected today is due soon, not overdue: it is overdue only once
    ``as_of`` is past the quote's expected date. Fully received lines are
    counted in the summary but not listed.
    """
    cutoff = _day(as_of, "as_of")
    if type(due_within_days) is not int or not 0 <= due_within_days <= 365:
        raise ValueError("due_within_days must be a whole number from 0 to 365")
    lines, complete = [], 0
    for row in rows:
        ordered = _quantity(row["ordered_quantity"], "ordered_quantity", positive=True)
        received = _quantity(row["received_quantity"], "received_quantity")
        if received > ordered:
            raise ValueError("received_quantity cannot exceed ordered_quantity")
        expected = _day(row["expected_date"], "expected_date")
        outstanding = ordered - received
        if not outstanding:
            complete += 1
            continue
        delta = (expected - cutoff).days
        status = "overdue" if delta < 0 else "due_soon" if delta <= due_within_days else "scheduled"
        lines.append({
            "purchase_order_id": row["purchase_order_id"], "po_line_id": row["po_line_id"],
            "supplier_id": row["supplier_id"], "item_id": row["item_id"],
            "currency": row["currency"], "expected_date": expected.isoformat(),
            "ordered_quantity": ordered, "received_quantity": received,
            "outstanding_quantity": outstanding, "status": status,
            "days_overdue": max(0, -delta), "days_until_due": max(0, delta),
        })
    lines.sort(key=lambda line: (line["expected_date"], line["po_line_id"]))
    by_supplier, by_currency = {}, {}
    for line in lines:
        supplier = by_supplier.setdefault((line["supplier_id"], line["currency"]), {
            "supplier_id": line["supplier_id"], "currency": line["currency"],
            "outstanding_lines": 0, "overdue_lines": 0, "outstanding_quantity": 0})
        supplier["outstanding_lines"] += 1
        supplier["overdue_lines"] += line["status"] == "overdue"
        supplier["outstanding_quantity"] += line["outstanding_quantity"]
        currency = by_currency.setdefault(line["currency"], {
            "currency": line["currency"], "outstanding_lines": 0, "outstanding_quantity": 0})
        currency["outstanding_lines"] += 1
        currency["outstanding_quantity"] += line["outstanding_quantity"]
    return {
        "lines": lines,
        "by_supplier": [by_supplier[key] for key in sorted(by_supplier)],
        "by_currency": [by_currency[key] for key in sorted(by_currency)],
        "summary": {
            "as_of": cutoff.isoformat(), "due_within_days": due_within_days,
            "outstanding_lines": len(lines),
            "overdue_lines": sum(line["status"] == "overdue" for line in lines),
            "due_soon_lines": sum(line["status"] == "due_soon" for line in lines),
            "scheduled_lines": sum(line["status"] == "scheduled" for line in lines),
            "complete_lines": complete,
            "outstanding_quantity": sum(line["outstanding_quantity"] for line in lines),
            "overdue_quantity": sum(line["outstanding_quantity"] for line in lines
                                    if line["status"] == "overdue"),
        },
    }
