"""Order progress report: how far each customer order has shipped.

Pure stdlib aggregation over the order/shipment views fulfillment.py
already builds for the workspace (demand_fulfillment lines plus legacy
reservation lines, and shipment_status summaries). The workspace shows
lines one order at a time; this rolls them up so partially shipped and
not-started orders, and stock reserved but still unshipped, are visible
in one list. Quantities stay whole units exactly as recorded.
"""

from __future__ import annotations

from typing import Any, Iterable


def _qty(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def build_order_progress(
    orders: Iterable[Any], shipments: Iterable[Any]
) -> dict:
    shipment_counts: dict[str, int] = {}
    for shipment in shipments or []:
        if isinstance(shipment, dict) and shipment.get("order_ref"):
            ref = str(shipment["order_ref"])
            shipment_counts[ref] = shipment_counts.get(ref, 0) + 1

    rows = []
    for order in orders or []:
        if not isinstance(order, dict):
            continue
        lines = [l for l in order.get("lines") or [] if isinstance(l, dict)]
        ordered = sum(_qty(l.get("quantity")) for l in lines)
        reserved = sum(_qty(l.get("reserved")) for l in lines)
        shipped = sum(_qty(l.get("shipped")) for l in lines)
        delivered = sum(_qty(l.get("delivered")) for l in lines)
        outstanding = max(0, ordered - shipped)
        if ordered and shipped >= ordered:
            status = "fully_shipped"
        elif shipped:
            status = "partially_shipped"
        else:
            status = "not_started"
        ref = str(order.get("order_ref") or "")
        rows.append(
            {
                "order_ref": ref,
                "order_number": order.get("order_number") or ref,
                "customer_name": order.get("customer_name"),
                "lines": len(lines),
                "ordered": ordered,
                "reserved": reserved,
                "shipped": shipped,
                "delivered": delivered,
                "outstanding": outstanding,
                # Stock still held for this order that has yet to ship;
                # it cannot exceed what is still outstanding.
                "reserved_unshipped": min(reserved, outstanding),
                "shipments": shipment_counts.get(ref, 0),
                "status": status,
            }
        )

    # Work needing attention first: partial, then not started, then done.
    rank = {"partially_shipped": 0, "not_started": 1, "fully_shipped": 2}
    rows.sort(key=lambda r: (rank[r["status"]], -r["outstanding"], r["order_ref"]))
    summary = {
        "orders": len(rows),
        "fully_shipped": sum(1 for r in rows if r["status"] == "fully_shipped"),
        "partially_shipped": sum(
            1 for r in rows if r["status"] == "partially_shipped"
        ),
        "not_started": sum(1 for r in rows if r["status"] == "not_started"),
        "total_ordered": sum(r["ordered"] for r in rows),
        "total_shipped": sum(r["shipped"] for r in rows),
        "total_outstanding": sum(r["outstanding"] for r in rows),
    }
    return {"orders": rows, "summary": summary}
