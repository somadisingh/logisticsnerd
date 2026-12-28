"""Regression tests for the Phase 5 data audit."""
import unittest
from unittest.mock import patch

import ministral_phase5 as seed


class SeedAudit(unittest.TestCase):
    def test_seed(self):
        groups = seed.audit()
        self.assertEqual(sum(map(len, groups.values())), 200)
        self.assertEqual(sum(len(t) for g in groups.values() for t in g.values()), 510)
        self.assertEqual(seed.hashes(), seed.evaluation.read(seed.ROOT / 'manifest.json'))

    def test_changed_quantity_or_extra_answer(self):
        turns = [['Need 136 buttons in cards of 9', '16 cards'], ['Spare?', '8 buttons']]
        seed.check_math('buttons', turns)
        for bad in ('7 buttons', '8 or 9 buttons', 'None'):
            turns[1][1] = bad
            with self.assertRaisesRegex(ValueError, 'incorrect numerical'):
                seed.check_math('buttons', turns)

    def test_unchecked_quantity(self):
        with self.assertRaisesRegex(ValueError, 'missing numerical'):
            seed.check_math('new', [['Just 23 arrived', 'Count them again.']])

    def test_cent_distribution(self):
        self.assertEqual(seed.distribute(10, 3)[0], seed.numbers('3.34 3.33 3.33'))

    def test_archive_collision(self):
        row = seed.evaluation.lines(seed.ROOT / 'arithmetic.jsonl')[0]
        question = row['turns'][0][0].replace('87', '123').upper()
        with patch.object(seed, 'protected', return_value=[question]):
            with self.assertRaisesRegex(ValueError, 'Possible leakage'):
                seed.audit()
