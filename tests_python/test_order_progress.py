import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from logistics_persistence.order_progress import build_order_progress  # noqa: E402

ORDERS = [
    {
        "order_ref": "o1",
        "order_number": "SO-1",
        "customer_name": "Ada",
        "lines": [
            {"item_id": 1, "quantity": 10, "reserved": 4, "shipped": 6,
             "delivered": 6, "status": "partial"},
            {"item_id": 2, "quantity": 5, "reserved": 5, "shipped": 0,
             "delivered": 0, "status": "allocated"},
        ],
    },
    {
        "order_ref": "o2",
        "order_number": "SO-2",
        "lines": [
            {"item_id": 1, "quantity": 3, "reserved": 0, "shipped": 3,
             "delivered": 2, "status": "shipped"},
        ],
    },
    {
        "order_ref": "o3",
        "order_number": "SO-3",
        "lines": [
            {"item_id": 9, "quantity": 2, "reserved": 0, "shipped": 0,
             "delivered": None, "status": "open"},
        ],
    },
]
SHIPMENTS = [
    {"shipment_id": 1, "order_ref": "o1", "status": "dispatched",
     "total_quantity": 6},
    {"shipment_id": 2, "order_ref": "o2", "status": "delivered",
     "total_quantity": 3},
]


def test_per_order_totals_and_status():
    out = build_order_progress(ORDERS, SHIPMENTS)
    by_ref = {o["order_ref"]: o for o in out["orders"]}
    assert by_ref["o1"]["ordered"] == 15
    assert by_ref["o1"]["shipped"] == 6
    assert by_ref["o1"]["outstanding"] == 9
    assert by_ref["o1"]["status"] == "partially_shipped"
    assert by_ref["o2"]["status"] == "fully_shipped"
    assert by_ref["o3"]["status"] == "not_started"


def test_reserved_but_unshipped_flag():
    out = build_order_progress(ORDERS, SHIPMENTS)
    by_ref = {o["order_ref"]: o for o in out["orders"]}
    # o1 still holds reserved stock that has not shipped.
    assert by_ref["o1"]["reserved_unshipped"] == 9
    assert by_ref["o2"]["reserved_unshipped"] == 0


def test_summary_counts():
    out = build_order_progress(ORDERS, SHIPMENTS)
    assert out["summary"]["orders"] == 3
    assert out["summary"]["fully_shipped"] == 1
    assert out["summary"]["partially_shipped"] == 1
    assert out["summary"]["not_started"] == 1
    assert out["summary"]["total_outstanding"] == 11


def test_shipment_counts_per_order():
    out = build_order_progress(ORDERS, SHIPMENTS)
    by_ref = {o["order_ref"]: o for o in out["orders"]}
    assert by_ref["o1"]["shipments"] == 1
    assert by_ref["o3"]["shipments"] == 0


def test_empty():
    out = build_order_progress([], [])
    assert out["orders"] == []
    assert out["summary"]["orders"] == 0


def test_endpoint_wiring():
    base = os.path.join(os.path.dirname(__file__), "..", "logistics_persistence")
    api = os.path.join(base, "fulfillment_api.py")
    if not os.path.exists(api):
        return
    src = open(api, encoding="utf-8").read()
    assert "/order-progress" in src
