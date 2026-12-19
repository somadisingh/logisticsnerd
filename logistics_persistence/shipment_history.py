"""Shared fictional shipment-history fixture for local-AI team testing.

Rows are the exact 30 shipments / 39 warehouse movements (1-30 Nov 2026)
shared with the team on 2026-12-17; see fixtures/shipment_history/.
Loading goes through the existing stock/shipment commands only (no raw
movement writes) and every command carries a stable idempotency key, so
rerunning the seed changes nothing.
"""
import csv
import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

FIXTURE_DIR = Path(__file__).parent / 'fixtures' / 'shipment_history'
WINDOW_START = date(2026, 11, 1)
WINDOW_END = date(2026, 11, 30)
# ASSUMPTION for Somaditya/Dennis to confirm: "more than 10% below normal"
# means current on-hand < 0.9 x mean daily on-hand over 1-30 Nov 2026.
# Configurable via below_normal(threshold=...); not one of the five
# shared scenarios, which are answered exactly in scenario_answers().
BELOW_NORMAL_THRESHOLD = 0.9
LANE_BASE_FEE_USD = {
    ('W1 Northgate DC', 'Boston'): 120,
    ('W1 Northgate DC', 'Philadelphia'): 135,
    ('W2 Riverside DC', 'Richmond'): 150,
    ('W2 Riverside DC', 'Columbus'): 165,
    ('W1 Northgate DC', 'Atlanta'): 190,
}


def load_rows():
    with open(FIXTURE_DIR / 'shipments.csv', newline='') as handle:
        shipments = list(csv.DictReader(handle))
    with open(FIXTURE_DIR / 'warehouse_movements.csv', newline='') as handle:
        movements = list(csv.DictReader(handle))
    return shipments, movements


def _hours(start, end):
    return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds() / 3600


def _delay_by(shipments, field):
    groups = {}
    for row in shipments:
        if not row['delivered_at']:
            continue
        group = groups.setdefault(row[field], {'delivered': 0, 'late': 0,
                                                'hours_late': 0.0, 'hours_in_shipment': 0.0})
        group['delivered'] += 1
        late = max(0.0, _hours(row['promised_delivery'], row['delivered_at']))
        group['late'] += bool(late)
        group['hours_late'] += late
        group['hours_in_shipment'] += _hours(row['dispatched_at'], row['delivered_at'])
    for group in groups.values():
        group['late_ratio'] = round(group['hours_late'] / group['hours_in_shipment'], 4)
    return groups


def scenario_answers(shipments=None, movements=None):
    """The five shared scenarios, computed from the fixture rows only."""
    if shipments is None or movements is None:
        shipments, movements = load_rows()
    goods = {}
    for row in movements:
        group = goods.setdefault(row['warehouse'], {'receipt_lines': 0, 'units_received': 0,
                                                     'dispatch_lines': 0, 'units_dispatched': 0})
        kind = 'receipt' if row['movement_type'] == 'receipt' else 'dispatch'
        group[f'{kind}_lines'] += 1
        group[f'units_{"received" if kind == "receipt" else "dispatched"}'] += int(row['quantity'])

    def cost(row):
        quantity = int(row['quantity'])
        return round(LANE_BASE_FEE_USD[(row['warehouse'], row['destination_city'])]
                     + 0.85 * quantity * float(row['weight_kg'])
                     + 45 * quantity * float(row['volume_m3']), 2)

    reliability = {}
    for row in shipments:
        lane = f"{row['warehouse'].split()[0]} to {row['destination_city']}"
        group = reliability.setdefault((lane, row['carrier']),
                                       {'shipments': 0, 'on_time': 0, 'late': 0, 'undelivered': 0})
        group['shipments'] += 1
        if not row['delivered_at']:
            group['undelivered'] += 1
        elif row['delivered_at'] <= row['promised_delivery']:
            group['on_time'] += 1
        else:
            group['late'] += 1
    for group in reliability.values():
        group['on_time_rate'] = round(group['on_time'] / group['shipments'], 3)

    return {
        'delay_by_customer': _delay_by(shipments, 'customer'),
        'delay_by_carrier': _delay_by(shipments, 'carrier'),
        'goods_by_warehouse': goods,
        'shipping_cost': {
            'per_kg_usd': 0.85, 'per_m3_usd': 45,
            'lane_base_fee_usd': {f'{warehouse} to {city}': fee
                                  for (warehouse, city), fee in LANE_BASE_FEE_USD.items()},
            'worked_example_usd': cost(shipments[0]),
            'all_rows_match_rate_card': all(cost(row) == float(row['cost_usd']) for row in shipments),
        },
        'carrier_reliability_by_lane': {f'{lane} | {carrier}': group
                                        for (lane, carrier), group in reliability.items()},
    }


def below_normal(movements=None, threshold=BELOW_NORMAL_THRESHOLD):
    """Flag warehouse/items whose 30 Nov on-hand is below threshold x normal.

    Normal = mean end-of-day on-hand over 1-30 Nov 2026 (assumption above).
    """
    if movements is None:
        _, movements = load_rows()
    daily = defaultdict(int)
    for row in movements:
        sign = 1 if row['movement_type'] == 'receipt' else -1
        daily[(row['warehouse'], row['item'], row['date'])] += sign * int(row['quantity'])
    result = []
    for warehouse, item in sorted({(row['warehouse'], row['item']) for row in movements}):
        balance, total = 0, 0
        day = WINDOW_START
        while day <= WINDOW_END:
            balance += daily[(warehouse, item, day.isoformat())]
            total += balance
            day += timedelta(days=1)
        mean = total / 30
        result.append({'warehouse': warehouse, 'item': item, 'on_hand': balance,
                       'mean_daily_on_hand': round(mean, 4), 'threshold': threshold,
                       'below_normal': balance < threshold * mean})
    return result


def seed_shipment_history(conn, actor_ref='soma'):
    """Replay-safe load through existing commands; rerunning is a no-op.

    Receipts load before dispatches: a few fixture dispatches predate the
    receipt that covers them, and reservations need available stock. The
    recorded receipt/dispatch dates are the fixture dates either way.
    """
    from . import core, stock

    shipments, movements = load_rows()
    effective = datetime(2026, 11, 1, tzinfo=timezone.utc)

    def binding(kind, key, snapshot):
        return core.bind_reference(conn, kind, key, {'fixture': True, **snapshot},
                                   f'shipment-history-v1:binding:{kind}:{key}',
                                   effective_at=effective)['id']

    items = {row['item']: binding('item', f"shipment-history:{row['item']}",
                                  {'name': row['item_name'], 'unit': 'each',
                                   'weight_kg': row['weight_kg'],
                                   'volume_m3': row['volume_m3']})
             for row in shipments}
    locations = {name: binding('location', f'shipment-history:{name}', {'name': name})
                 for name in sorted({row['warehouse'] for row in shipments})}
    for row in shipments:
        binding('customer', f"shipment-history:{row['customer']}",
                {'name': row['customer'], 'destination_city': row['destination_city'],
                 'destination_state': row['destination_state']})
        binding('carrier', f"shipment-history:{row['carrier']}", {'name': row['carrier']})
    binding('actor', actor_ref, {'name': 'Development owner', 'can_approve_purchases': True})

    for row in movements:
        if row['movement_type'] != 'receipt':
            continue
        stock.receive(conn, items[row['item']], int(row['quantity']),
                      f"shipment-history:{row['movement_id']}",
                      f"shipment-history-v1:receipt:{row['movement_id']}",
                      location_id=locations[row['warehouse']], received_on=row['date'])

    for row in shipments:
        sid = row['shipment_id']
        demand = core.register_demand(
            conn, external_key=f'shipment-history:{sid}',
            order_ref=f'shipment-history-order:{sid}', item_id=items[row['item']],
            quantity=int(row['quantity']), currency='USD',
            required_by=date.fromisoformat(row['promised_delivery'][:10]),
            budget_minor=round(float(row['cost_usd']) * 100),
            idempotency_key=f'shipment-history-v1:demand:{sid}')['id']
        reservation = stock.reserve(
            conn, items[row['item']], int(row['quantity']), f'shipment-history:{sid}',
            f'shipment-history-v1:reserve:{sid}', as_of=row['dispatched_at'][:10],
            location_id=locations[row['warehouse']], demand_line_id=demand)
        if reservation['reserved'] != int(row['quantity']):
            raise RuntimeError(f'Fixture stock short for {sid}: {reservation}')
        shipment = stock.create_shipment(conn, sid, f'shipment-history-v1:shipment:{sid}',
                                         order_ref=f'shipment-history-order:{sid}')['shipment_id']
        stock.add_shipment_line(conn, shipment, reservation['reservation_id'],
                                int(row['quantity']), f'shipment-history-v1:line:{sid}')
        stock.dispatch(conn, shipment, row['carrier'], f'shipment-history-v1:dispatch:{sid}',
                       row['dispatched_at'][:10], tracking_ref=f'fixture:{sid}')
        # Fields the shipment tables do not carry ride on the tracking event.
        detail = json.dumps({field: row[field] for field in
                             ('warehouse', 'destination_city', 'destination_state', 'customer',
                              'promised_delivery', 'cost_usd', 'weight_kg', 'volume_m3')},
                            sort_keys=True)
        stock.record_tracking_event(
            conn, shipment, 'delivered' if row['delivered_at'] else 'in_transit',
            (row['delivered_at'] or row['dispatched_at']) + '+00:00',
            f'shipment-history-v1:event:{sid}', detail=detail)

    answers = scenario_answers(shipments, movements)
    return {'fixture': True, 'shipments': len(shipments), 'movements': len(movements),
            'receipts': sum(row['movement_type'] == 'receipt' for row in movements),
            'units_received': sum(g['units_received'] for g in answers['goods_by_warehouse'].values()),
            'units_dispatched': sum(g['units_dispatched'] for g in answers['goods_by_warehouse'].values()),
            'goods_by_warehouse': answers['goods_by_warehouse'],
            'below_normal': below_normal(movements)}
