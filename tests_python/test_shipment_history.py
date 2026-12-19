"""Five shared scenarios asserted against the exact fixture rows.

Expected values are those in fixtures/shipment_history/expected_answers.md,
shared with the team on 2026-12-17. No database or model is involved.
"""
import unittest

from logistics_persistence.shipment_history import below_normal, load_rows, scenario_answers


class ShipmentHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shipments, cls.movements = load_rows()
        cls.answers = scenario_answers(cls.shipments, cls.movements)

    def test_fixture_shape(self):
        self.assertEqual(len(self.shipments), 30)
        self.assertEqual(len(self.movements), 39)
        self.assertEqual([row['shipment_id'] for row in self.shipments],
                         [f'SH-{number:03d}' for number in range(1, 31)])

    def test_scenario_1_delay_by_customer(self):
        self.assertEqual(self.answers['delay_by_customer'], {
            'Acme Foods': {'delivered': 6, 'late': 3, 'hours_late': 92.0,
                           'hours_in_shipment': 572.0, 'late_ratio': 0.1608},
            'Bellwether Toys': {'delivered': 6, 'late': 5, 'hours_late': 121.0,
                                'hours_in_shipment': 607.0, 'late_ratio': 0.1993},
            'Cedar Hardware': {'delivered': 6, 'late': 5, 'hours_late': 140.0,
                               'hours_in_shipment': 768.0, 'late_ratio': 0.1823},
            'Dunmore Pharma': {'delivered': 6, 'late': 4, 'hours_late': 180.0,
                               'hours_in_shipment': 810.0, 'late_ratio': 0.2222},
            'Eastline Apparel': {'delivered': 5, 'late': 4, 'hours_late': 64.0,
                                 'hours_in_shipment': 709.0, 'late_ratio': 0.0903},
        })

    def test_scenario_2_delay_by_carrier(self):
        self.assertEqual(self.answers['delay_by_carrier'], {
            'BlueRail': {'delivered': 10, 'late': 4, 'hours_late': 30.0,
                         'hours_in_shipment': 1024.0, 'late_ratio': 0.0293},
            'CoastalFreight': {'delivered': 10, 'late': 10, 'hours_late': 299.0,
                               'hours_in_shipment': 1301.0, 'late_ratio': 0.2298},
            'SummitExpress': {'delivered': 9, 'late': 7, 'hours_late': 268.0,
                              'hours_in_shipment': 1141.0, 'late_ratio': 0.2349},
        })

    def test_scenario_3_goods_by_warehouse(self):
        self.assertEqual(self.answers['goods_by_warehouse'], {
            'W1 Northgate DC': {'receipt_lines': 5, 'units_received': 1210,
                                'dispatch_lines': 18, 'units_dispatched': 442},
            'W2 Riverside DC': {'receipt_lines': 4, 'units_received': 1090,
                                'dispatch_lines': 12, 'units_dispatched': 282},
        })

    def test_scenario_4_shipping_cost_rate_card(self):
        cost = self.answers['shipping_cost']
        self.assertEqual(cost['worked_example_usd'], 143.05)
        self.assertTrue(cost['all_rows_match_rate_card'])
        self.assertEqual(cost['lane_base_fee_usd'], {
            'W1 Northgate DC to Boston': 120, 'W1 Northgate DC to Philadelphia': 135,
            'W2 Riverside DC to Richmond': 150, 'W2 Riverside DC to Columbus': 165,
            'W1 Northgate DC to Atlanta': 190})

    def test_scenario_5_carrier_reliability_by_lane(self):
        expected = {
            'W1 to Boston | BlueRail': (2, 2, 0, 0, 1.0),
            'W1 to Boston | CoastalFreight': (2, 0, 2, 0, 0.0),
            'W1 to Boston | SummitExpress': (2, 1, 1, 0, 0.5),
            'W1 to Philadelphia | BlueRail': (2, 1, 1, 0, 0.5),
            'W1 to Philadelphia | CoastalFreight': (2, 0, 2, 0, 0.0),
            'W1 to Philadelphia | SummitExpress': (2, 0, 2, 0, 0.0),
            'W2 to Richmond | BlueRail': (2, 1, 1, 0, 0.5),
            'W2 to Richmond | CoastalFreight': (2, 0, 2, 0, 0.0),
            'W2 to Richmond | SummitExpress': (2, 0, 2, 0, 0.0),
            'W2 to Columbus | BlueRail': (2, 2, 0, 0, 1.0),
            'W2 to Columbus | CoastalFreight': (2, 0, 2, 0, 0.0),
            'W2 to Columbus | SummitExpress': (2, 0, 2, 0, 0.0),
            'W1 to Atlanta | BlueRail': (2, 0, 2, 0, 0.0),
            'W1 to Atlanta | CoastalFreight': (2, 0, 2, 0, 0.0),
            'W1 to Atlanta | SummitExpress': (2, 1, 0, 1, 0.5),
        }
        actual = {key: (group['shipments'], group['on_time'], group['late'],
                        group['undelivered'], group['on_time_rate'])
                  for key, group in self.answers['carrier_reliability_by_lane'].items()}
        self.assertEqual(actual, expected)

    def test_below_normal_assumption_is_configurable(self):
        # Assumption (confirm with Somaditya/Dennis): normal = mean daily
        # on-hand over 1-30 Nov; flag current < 0.9 x mean. Nothing flags.
        rows = below_normal(self.movements)
        self.assertEqual(len(rows), 6)
        self.assertFalse(any(row['below_normal'] for row in rows))
        by_key = {(row['warehouse'], row['item']): row for row in rows}
        self.assertEqual(by_key[('W1 Northgate DC', 'IT-100')]['on_hand'], 531)
        self.assertEqual(by_key[('W1 Northgate DC', 'IT-100')]['mean_daily_on_hand'], 376.5667)
        # Received less dispatched reconciles to final on-hand.
        self.assertEqual(sum(row['on_hand'] for row in rows), 2300 - 724)
        self.assertTrue(any(row['below_normal']
                            for row in below_normal(self.movements, threshold=2.0)))


if __name__ == '__main__':
    unittest.main()
