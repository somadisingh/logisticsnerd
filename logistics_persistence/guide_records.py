"""Project only the verified facts needed by the on-device read-only guide."""
from collections import Counter
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import Field, model_validator

from . import fulfillment, purchasing, records, stock
from .errors import NotFound, ValidationError
from .http_models import Input, PositivePathInt


class GuideSelection(Input):
    kind: Literal['allocation', 'approval', 'receipt', 'shipping']
    demand_line_id: PositivePathInt | None = None
    purchase_line_id: PositivePathInt | None = None
    purchase_order_id: PositivePathInt | None = None
    order_ref: Annotated[str, Field(min_length=1, max_length=200)] | None = None
    shipment_id: PositivePathInt | None = None

    @model_validator(mode='after')
    def verify_selection(self):
        required = {
            'allocation': {'demand_line_id', 'purchase_line_id'},
            'approval': {'purchase_order_id'},
            'receipt': {'purchase_line_id'},
            'shipping': {'order_ref'},
        }[self.kind]
        selected = set(self.model_dump(exclude={'kind'}, exclude_none=True))
        optional = {'shipment_id'} if self.kind == 'shipping' else set()
        if not required <= selected <= required | optional:
            raise ValueError('Choose the records for the selected workspace task.')
        return self


def _line(conn, line_id):
    line = conn.execute("""
        SELECT l.id, l.item_id, l.quantity, p.id AS purchase_id, p.status, p.currency,
            supplier.external_key AS supplier_key
        FROM logistics.purchase_order_lines l JOIN logistics.purchase_orders p ON p.id=l.purchase_order_id
        JOIN logistics.core_bindings supplier ON supplier.id=p.supplier_id
        WHERE l.id=%s
    """, (line_id,)).fetchone()
    if line is None:
        raise NotFound('The selected purchase line is unavailable.')
    return line


def _shortage(conn, demand):
    position = purchasing._demand_position(conn, demand['id'])
    return max(0, demand['quantity'] - position['shipped'] - position['reserved'] - position['inbound'])


def _allocation(conn, selection, at, facts, blockers):
    line = _line(conn, selection.purchase_line_id)
    demand = conn.execute("""
        SELECT id, order_ref, item_id, quantity, currency FROM logistics.demand_lines WHERE id=%s
    """, (selection.demand_line_id,)).fetchone()
    if demand is None or demand['item_id'] != line['item_id'] or demand['currency'] != line['currency']:
        raise NotFound('The selected purchase and customer lines do not match.')
    number = records.submitted_order_number(conn, demand['order_ref'])
    if number is None:
        raise NotFound('The customer order for the selected line could not be verified.')
    allocation = conn.execute("""
        SELECT COALESCE(sum(quantity), 0) AS allocated,
               max(id) FILTER (WHERE demand_line_id=%s) AS matched
        FROM logistics.purchase_allocations WHERE po_line_id=%s
    """, (demand['id'], line['id'])).fetchone()
    other_supplier = conn.execute("""
        SELECT 1 FROM logistics.purchase_allocations a
        JOIN logistics.purchase_order_lines l ON l.id=a.po_line_id
        JOIN logistics.purchase_orders p ON p.id=l.purchase_order_id
        JOIN logistics.core_bindings s ON s.id=p.supplier_id
        WHERE a.demand_line_id=%s AND s.external_key<>%s LIMIT 1
    """, (demand['id'], line['supplier_key'])).fetchone()
    remaining = line['quantity'] - allocation['allocated']
    shortage = _shortage(conn, demand)
    facts.update({
        'Customer order': number, 'Order reference': demand['order_ref'], 'Customer line': demand['id'],
        'Purchase order': line['purchase_id'], 'Purchase line': line['id'], 'Purchase status': line['status'],
        'Unallocated purchase quantity': remaining, 'Remaining customer shortage': shortage,
        'Usable free stock for the item': stock.usable_available(conn, line['item_id'], at.date().isoformat()),
    })
    if allocation['matched'] is not None:
        facts['Existing allocation'] = allocation['matched']
    if line['status'] != 'draft' or remaining <= 0 or shortage <= 0 or allocation['matched'] or other_supplier:
        blockers['allocate'] = 'The selected lines are not eligible for a new allocation in Purchasing. Check the purchase status, quantities and existing allocations.'


def _approval(conn, selection, at, actor_ref, facts, blockers):
    po = purchasing.get_purchase_order(conn, purchase_order_id=selection.purchase_order_id)
    lines = po['lines']
    if len(lines) > 100 or sum(len(line['allocations']) for line in lines) > 200:
        raise ValidationError('This purchase is too large to verify in the guide.')
    demand_totals = Counter()
    for line in lines:
        for allocation in line['allocations']:
            demand_totals[allocation['demand_line_id']] += allocation['quantity']
    demands = conn.execute("""
        SELECT id, quantity FROM logistics.demand_lines WHERE id = ANY(%s) ORDER BY id
    """, (sorted(demand_totals),)).fetchall()
    fully_allocated = bool(lines) and all(
        sum(a['quantity'] for a in line['allocations']) == line['quantity'] for line in lines)
    shortage_fits = len(demands) == len(demand_totals) and all(
        demand_totals[row['id']] <= _shortage(conn, row) for row in demands)
    items = sorted({line['item_id'] for line in lines})
    usable = {item: stock.usable_available(conn, item, at.date().isoformat()) for item in items}
    approver = conn.execute("""
        SELECT 1 FROM logistics.core_bindings WHERE kind='actor' AND external_key=%s
        AND valid_from<=%s AND valid_to IS NULL AND snapshot->'can_approve_purchases'='true'::jsonb
    """, (actor_ref, at)).fetchone()
    facts.update({'Purchase order': po['id'], 'Purchase status': po['status'], 'Purchase lines': len(lines),
                  'Fully allocated': 'Yes' if fully_allocated else 'No',
                  'Allocations fit current shortage': 'Yes' if shortage_fits else 'No',
                  'Approval permission verified': 'Yes' if approver else 'No'})
    facts.update({f'Usable free stock for item #{item}': quantity for item, quantity in usable.items()})
    if po['status'] != 'draft' or not approver or not fully_allocated or not shortage_fits or any(q > 0 for q in usable.values()):
        blockers['approve'] = 'The selected purchase does not pass the current status, permission, allocation, shortage and stock checks. Recheck the facts before approval.'


def _receipt(conn, selection, facts, blockers):
    line = _line(conn, selection.purchase_line_id)
    progress = purchasing.purchase_progress(conn, purchase_order_id=line['purchase_id'])
    current = next(item for item in progress['lines'] if item['id'] == line['id'])
    allocations = current['allocations']
    if len(allocations) > 24:
        raise ValidationError('This purchase line has too many allocations to verify in the guide.')
    facts.update({'Purchase order': line['purchase_id'], 'Purchase line': line['id'], 'Purchase status': line['status'],
                  'Ordered quantity': line['quantity'], 'Received quantity': current['received_quantity'],
                  'Outstanding quantity': current['outstanding_quantity']})
    for allocation in allocations:
        facts[f"Allocation #{allocation['id']}"] = (
            f"Customer line #{allocation['demand_line_id']} · {allocation['outstanding_quantity']} outstanding")
    if line['status'] != 'approved' or current['outstanding_quantity'] <= 0:
        blockers['receive'] = 'The selected purchase line is not approved with a positive outstanding quantity.'
        blockers['reserve-receipt'] = blockers['receive']
    elif not any(a['outstanding_quantity'] > 0 for a in allocations):
        blockers['reserve-receipt'] = 'The selected line has no customer allocation with a positive outstanding quantity.'


def _shipping(conn, selection, facts, blockers):
    snapshot = fulfillment.guidance_snapshot(conn, selection.order_ref, shipment_id=selection.shipment_id)
    if len(snapshot['reservations']) > 24:
        raise ValidationError('This order has too many reservations to verify in the guide.')
    facts.update({'Customer order': snapshot['order_number'], 'Order reference': snapshot['order_ref']})
    for reservation in snapshot['reservations']:
        facts[f"Reservation #{reservation['id']}"] = (
            f"{reservation['item']} · {reservation['location']} · {reservation['available']} available to plan")
    shipment = snapshot.get('shipment')
    if shipment:
        facts.update({'Shipment': shipment['shipment_number'], 'Shipment status': shipment['status'],
                      'Shipment lines': shipment['line_count']})
    if not any(row['available'] > 0 for row in snapshot['reservations']):
        blockers['plan'] = 'This order has no active reservation with units available to plan.'
    if not shipment or shipment['status'] != 'draft' or not shipment['line_count']:
        blockers['dispatch'] = 'Select a matching draft shipment with saved lines before reviewing dispatch.'
    if not shipment or shipment['status'] == 'draft':
        blockers['delivery-event'] = 'Select a dispatched shipment for this order before reviewing carrier updates.'


def read_selection(conn, selection, actor_ref):
    facts, blockers = {}, {}
    at = datetime.now(timezone.utc)
    if selection.kind == 'shipping':
        _shipping(conn, selection, facts, blockers)
    else:
        with fulfillment._snapshot(conn):
            if selection.kind == 'allocation':
                _allocation(conn, selection, at, facts, blockers)
            elif selection.kind == 'approval':
                _approval(conn, selection, at, actor_ref, facts, blockers)
            else:
                _receipt(conn, selection, facts, blockers)
    return {'selection': selection.model_dump(exclude_none=True), 'facts': facts, 'blockers': blockers}
