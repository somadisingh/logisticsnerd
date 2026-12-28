import unittest

import check_ministral_phase6 as check
import ministral_phase6 as sft


class Phase6(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batches, cls.valid = sft.inputs()

    def test_disjoint_deterministic_training_arms(self):
        seen = set()
        for arm in sft.CATEGORIES:
            pilot = sft.sample(self.batches, arm, 24)
            full = sft.sample(self.batches, arm, 0)
            self.assertEqual(pilot, full[:24])
            for key, _ in full:
                self.assertNotIn(key, seen)
                seen.add(key)
        self.assertEqual(len(seen), 2500)

    def test_integer_and_stop(self):
        for case, expected in [('tape-spoilage', (13*85+15+99)//100),
                               ('refund-fee', 2780*2-2780+130), ('weighbridge', 4720-3350)]:
            _, target, patterns = self.valid['4'][case][0]
            self.assertEqual(str(expected), target)
            self.assertTrue(sft.passed(target, 'stop', patterns))
            self.assertFalse(sft.passed(target + ' kg', 'stop', patterns))
            self.assertFalse(sft.passed(target, 'length', patterns))

    def test_reference_hits(self):
        for group in self.valid.values():
            for turns in group.values():
                for q, target, patterns in turns:
                    self.assertTrue(sft.passed(target, 'stop', patterns), q)

    def test_validation_loss_is_token_weighted(self):
        self.assertEqual(check.loss([dict(tokens=3, loss=1), dict(tokens=1, loss=5)]), 2)

    def test_missing_validation_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            check.verify_rows([], self.valid)

    def test_regression_blocks_replication(self):
        base = [dict(id=k, arm=k, ok=k != '1', loss=3., tokens=1) for k in sft.CATEGORIES]
        improved = [dict(r, ok=True, loss=1.) for r in base]
        data = {k: {'12': {'rows': [r]}, '24': {'rows': improved}} for k, r in zip(sft.CATEGORIES, improved)}
        data['stock'] = base
        self.assertTrue(check.compare(data, {})['1']['replicate'])
        self.assertFalse(check.compare(data, {'1': {'2': 'unsupported claim'}})['1']['replicate'])

    def test_archived_screen(self):
        for prefix, arms, rate in [('', list(sft.CATEGORIES), 2e-5), ('low-rate-', ['1'], 5e-6)]:
            path = sft.ROOT / (prefix + 'screen.json')
            data = check.read(path)
            review = check.read(sft.ROOT / (prefix + 'review.json'))
            self.assertEqual(check.sha(path), review['sha256'])
            check.verify(data, self.batches, self.valid, arms, rate)
            scores = check.compare(data, review['flips'], arms, review.get('block', {}))
            self.assertFalse(any(score['replicate'] for score in scores.values()))
            if prefix:
                self.assertEqual(data['stock'], check.read(sft.ROOT / 'screen.json')['stock'])
                self.assertEqual(scores['1']['target_hits'], [1, 2, 1])
            else:
                self.assertTrue(check.compare(data, review['flips'])['5']['replicate'])
                self.assertEqual(scores['5']['total'], [6, 8])
