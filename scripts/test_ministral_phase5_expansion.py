"""Regression checks for Phase 5 expansion data, independent of model code."""
from copy import deepcopy
import re
import unittest

import ministral_phase5_expansion as pool


class ExpansionAudit(unittest.TestCase):
    def test_combined_counts(self):
        batches = pool.audit()
        groups = [group for batch in batches for group in batch.values()]
        self.assertEqual(sum(map(len, groups)), 2500)
        self.assertEqual(sum(len(turns) for group in groups for turns in group.values()), 6946)

    def test_no_future_information(self):
        terms = re.compile(r'\b(?:Ada|mugs|hats)\b')
        pool.check_context('example', [['Ada needs mugs', 'How many mugs does Ada need?']], terms)
        with self.assertRaisesRegex(ValueError, 'missing from user history'):
            pool.check_context('example', [['Ada needs mugs', 'Ada needs hats.'],
                                           ['Actually hats', 'How many hats?']], terms)

    def test_every_numerical_result_is_checked(self):
        for row in pool.lines(pool.ROOT / 'arithmetic.jsonl'):
            family = row['id'].split('-')[1]
            turns = row['turns']
            self.assertTrue(pool.check_numbers(family, turns), row['id'])
            for i, (_, answer) in enumerate(turns):
                for match in re.finditer(r'\d+(?:\.\d+)?', answer):
                    changed = deepcopy(turns)
                    changed[i][1] = answer[:match.start()] + '9' + answer[match.start():]
                    self.assertFalse(pool.check_numbers(family, changed), row['id'])

    def test_missing_pack_size_requires_clarification(self):
        turns = [['Need 45 mugs at £12 per case', 'How many in a case?'],
                 ['8 each', '6 cases for £72']]
        self.assertTrue(pool.check_numbers('cases', turns))
        turns[0][1] = 'Guessing 6 cases.'
        self.assertFalse(pool.check_numbers('cases', turns))
