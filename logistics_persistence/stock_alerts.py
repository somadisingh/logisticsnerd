"""Stock alerts report: what needs attention before it blocks an order.

Pure classification over rows the caller already reads (lot levels, stock
levels, demand fulfillment), so it is unit-testable without a database.
Expiry follows stock.lots: a lot is expired only once as_of is past its
expiry date, so stock expiring today is still usable today.
"""
from __future__ import annotations

from datetime import date, timedelta

_SEVERITY_ORDER = {"critical": 0, "warning": 1, "info": 2}


def _day(value, label):
    if isinstance(value, str):
        try:
            value = date.fromisoformat(value)
        except ValueError:
            raise ValueError(f"{label} must be a YYYY-MM-DD date") from None
    if type(value) is not date:
        raise ValueError(f"{label} must be a YYYY-MM-DD date")
    return value


def build_stock_alerts(*, as_of, expiry_within_days=30, lots, levels, demands):
    """Classify lot/level/demand rows into severity-ordered alerts."""
    as_of = _day(as_of, "as_of")
    if type(expiry_within_days) is not int or not 0 <= expiry_within_days <= 365:
        raise ValueError("expiry_within_days must be an integer from 0 through 365")
    horizon = as_of + timedelta(days=expiry_within_days)
    alerts = []

    for row in lots:
        on_hand, allocated = row["on_hand"], row.get("allocated") or 0
        expiry = row.get("expiry_date")
        expiry = _day(expiry, "expiry_date") if expiry else None
        expired = bool(expiry and as_of > expiry)
        base = {"lot_id": row["lot_id"], "item_id": row["item_id"],
                "lot_number": row.get("lot_number"), "on_hand": on_hand,
                "allocated": allocated,
                "expiry_date": expiry.isoformat() if expiry else None}
        if on_hand > 0 and expired:
            alerts.append(base | {"kind": "expired_lot", "severity": "critical",
                                  "days_overdue": (as_of - expiry).days})
        elif on_hand > 0 and expiry and expiry <= horizon:
            alerts.append(base | {"kind": "expiring_lot", "severity": "warning",
                                  "days_left": (expiry - as_of).days})
        if on_hand > 0 and row.get("on_hold"):
            alerts.append(base | {"kind": "held_lot", "severity": "warning"})
        if allocated > 0 and (expired or row.get("on_hold")):
            # Reserved against stock that cannot ship: the order looks
            # allocated but will fail at dispatch.
            alerts.append(base | {"kind": "allocated_unusable_lot", "severity": "critical",
                                  "reason": "expired" if expired else "on_hold"})

    for row in levels:
        available = row["on_hand"] - row["reserved"]
        base = {"item_id": row["item_id"], "location_id": row["location_id"],
                "on_hand": row["on_hand"], "reserved": row["reserved"],
                "available": available}
        if available < 0:
            alerts.append(base | {"kind": "over_reserved", "severity": "critical"})
        elif row["on_hand"] > 0 and available == 0:
            alerts.append(base | {"kind": "fully_reserved", "severity": "info"})

    for row in demands:
        shortfall = row["quantity"] - row["reserved"] - row["shipped"]
        if shortfall > 0:
            alerts.append({"kind": "unfulfilled_demand", "severity": "warning",
                           "demand_line_id": row["demand_line_id"],
                           "order_ref": row.get("order_ref"), "item_id": row["item_id"],
                           "quantity": row["quantity"], "reserved": row["reserved"],
                           "shipped": row["shipped"], "shortfall": shortfall})

    alerts.sort(key=lambda a: (_SEVERITY_ORDER[a["severity"]], a["kind"],
                               a.get("lot_id") or a.get("demand_line_id") or 0,
                               a.get("item_id") or 0, a.get("location_id") or 0))
    by_severity = {name: 0 for name in _SEVERITY_ORDER}
    by_kind = {}
    for alert in alerts:
        by_severity[alert["severity"]] += 1
        by_kind[alert["kind"]] = by_kind.get(alert["kind"], 0) + 1
    return {"as_of": as_of.isoformat(), "expiry_within_days": expiry_within_days,
            "alerts": alerts,
            "summary": {"total": len(alerts), "by_severity": by_severity,
                        "by_kind": by_kind}}
