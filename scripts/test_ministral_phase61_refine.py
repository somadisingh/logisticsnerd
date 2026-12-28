"""Offline checks for the Phase 6.1 clarification refinement."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import check_ministral_phase61_refine as check


class MatchedStudy(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = check.run.audit()
        cls.data = check.read(check.RESULT)
        cls.review = check.read(check.REVIEW)

    def test_only_revision_cases_changed(self):
        previous = check.run.ev.lines(check.run.first.ROOT / 'train.jsonl')
        current = check.run.ev.lines(check.ROOT / 'train.jsonl')
        changed = [r for old, r in zip(previous, current, strict=True) if old != r]
        self.assertEqual(len(changed), 16)
        self.assertTrue(all(r['id'].endswith('-revise') for r in changed))
        self.assertEqual(len({a for r in current for q, a in r['turns']}), 102)

    def test_scores(self):
        check.verify(self.data)
        actual = check.compare(self.data, self.review)
        self.assertEqual(actual, check.read(check.ROOT / 'scores.json'))

    def test_changed_exposure(self):
        data = deepcopy(self.data)
        data['models']['refined']['trace']['steps'][-1]['tokens'] += 1
        with patch.object(check.run, 'audit', return_value=self.inputs):
            with self.assertRaisesRegex(ValueError, 'Budget'):
                check.verify(data)

    def test_pair_coverage(self):
        data = deepcopy(self.data)
        data['models']['rebuilt']['pairs'].pop()
        with patch.object(check.run, 'audit', return_value=self.inputs):
            with self.assertRaises(ValueError):
                check.verify(data)

    def test_existing_judgement_is_locked(self):
        review = deepcopy(self.review)
        prior = check.read(check.prev.REVIEW)['decisions']
        review['decisions'][next(iter(prior))] = 'pass'
        with self.assertRaisesRegex(ValueError, 'prior decision'):
            check.compare(self.data, review)

    def test_every_new_answer_reviewed(self):
        review = deepcopy(self.review)
        review['decisions'].popitem()
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            check.compare(self.data, review)
