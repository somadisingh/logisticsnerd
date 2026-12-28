"""Phase 6.1 checks require only the Python standard library and the local evidence."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import check_ministral_phase61 as audit
import ministral_phase61 as run


class RebuildTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train, cls.dev, cls.valid = run.audit()
        cls.data = audit.read(audit.RESULT)
        cls.review = audit.read(audit.REVIEW)

    def test_shapes(self):
        self.assertEqual(len(self.train), 48)
        self.assertEqual(sum(len(t) for _, t in self.train), 102)
        self.assertEqual(len({a for _, t in self.train for _, a in t}), 102)
        self.assertEqual(len(run.ev.criteria(self.dev)), 60)
        self.assertEqual(len({q for cases in self.dev.values() for turns in cases.values()
                              for q, _ in turns}), 60)

    def test_bad_quantity(self):
        rows = run.ev.lines(run.ROOT / 'train.jsonl')
        rows[0]['turns'][1][1] = 'That makes 60 kg, all received.'
        with patch.object(run.ev, 'lines', return_value=rows), self.assertRaisesRegex(ValueError, 'quantities'):
            run.audit()

    def test_replay(self):
        audit.verify(self.data)
        scores = audit.compare(self.data, self.review)
        self.assertEqual(scores, audit.read(audit.ROOT / "scores.json"))

    def test_checkpoint_mismatch(self):
        copy = deepcopy(self.data)
        copy['models']['24']['trace']['steps'][0]['loss'] += .01
        with patch.object(run, 'audit', return_value=(self.train, self.dev, self.valid)):
            with self.assertRaisesRegex(ValueError, 'Midpoint mismatch'):
                audit.verify(copy)

    def test_missing_answer(self):
        copy = deepcopy(self.data)
        copy['models']['original']['development'].pop()
        with patch.object(run, 'audit', return_value=(self.train, self.dev, self.valid)):
            with self.assertRaises(ValueError):
                audit.verify(copy)

    def test_incomplete_review(self):
        copy = deepcopy(self.review)
        copy['decisions'].popitem()
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            audit.compare(self.data, copy)

    def test_changed_review_target(self):
        copy = dict(self.review, sha256='0' * 64)
        with self.assertRaisesRegex(ValueError, 'another result'):
            audit.compare(self.data, copy)
