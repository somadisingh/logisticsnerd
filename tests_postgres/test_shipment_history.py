"""Shared shipment-history seed: replay-safe, reconciles to the fixture."""
from logistics_persistence.shipment_history import seed_shipment_history
from .common import PostgresCase


class ShipmentHistorySeedTests(PostgresCase):
    def counts(self):
        return {table: self.conn.execute(
            f'SELECT count(*) AS n FROM logistics.{table}').fetchone()['n']
            for table in ('shipments', 'shipment_dispatches', 'shipment_events',
                          'stock_reservations', 'demand_lines')}

    def test_seed_replays_and_reconciles(self):
        first = seed_shipment_history(self.conn)
        counts = self.counts()
        self.assertEqual(seed_shipment_history(self.conn), first)
        self.assertEqual(self.counts(), counts)
        self.assertEqual(counts, {'shipments': 30, 'shipment_dispatches': 30,
                                  'shipment_events': 30, 'stock_reservations': 30,
                                  'demand_lines': 30})
        self.assertEqual((first['shipments'], first['movements'], first['receipts']),
                         (30, 39, 9))
        self.assertEqual((first['units_received'], first['units_dispatched']), (2300, 724))
        movements = self.conn.execute(
            """SELECT movement_type, count(*) AS lines, sum(quantity) AS units
               FROM logistics.stock_movements GROUP BY movement_type""").fetchall()
        by_type = {row['movement_type']: (row['lines'], row['units']) for row in movements}
        self.assertEqual(by_type['receipt'], (9, 2300))
        self.assertEqual(by_type['shipment'], (30, -724))
        on_hand = self.conn.execute(
            'SELECT sum(quantity) AS units FROM logistics.stock_movements').fetchone()['units']
        self.assertEqual(on_hand, 2300 - 724)
        delivered = self.conn.execute(
            "SELECT count(*) AS n FROM logistics.shipment_events WHERE event='delivered'"
        ).fetchone()['n']
        self.assertEqual(delivered, 29)
