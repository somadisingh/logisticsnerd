"""Phase 6 large-screen design, data and trace tests. No GPU needed."""
from copy import deepcopy
import json
import hashlib
import unittest

import check_ministral_phase6_large as audit
import ministral_phase6_sweep as sweep


class LargeScreen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batches, cls.valid = audit.sft.inputs()

    def test_factor_isolation(self):
        variants = list(sweep.VARIANTS.values())
        self.assertTrue(all(len(v) == 1 for v in variants))
        for key, expected in [('rank', {4, 8, 16, 32}), ('depth', {4, 8, 16, 34}),
                              ('rate', {5e-6, 2e-5, 5e-5}), ('dropout', {0., .05, .1}),
                              ('seed', {41, 73, 109}), ('mlp', {True, False})]:
            self.assertEqual({(sweep.BASE | v)[key] for v in variants}, expected)
        self.assertEqual(len(sweep.configuration(sweep.BASE)['lora_parameters']['keys']), 3)
        config = sweep.configuration(sweep.BASE | sweep.VARIANTS['down'])
        self.assertIn('mlp.down_proj', config['lora_parameters']['keys'])

    def test_same_examples_and_orders(self):
        fixed = audit.order(self.batches, '2', sweep.BASE, sweep.SIZE)
        ids = {k for k, _ in fixed}
        self.assertEqual(len(ids), 48)
        seen = set()
        for name, arm, params, size, checkpoints in audit.design():
            order = audit.order(self.batches, arm, params, size)
            self.assertEqual(len(order), checkpoints[-1][0])
            if name.startswith('scale/'):
                self.assertFalse(seen.intersection(k for k, _ in order))
                seen.update(k for k, _ in order)
            else:
                for i in range(params['epochs']):
                    self.assertEqual({k for k, e in order if e == i+1}, ids)
                if params['seed'] == 41:
                    self.assertEqual(order[:48], fixed)
                else:
                    self.assertNotEqual(order, fixed)
        self.assertEqual(len(seen), 640)
        self.assertTrue(ids <= seen)

    def test_trace_tampering(self):
        config = sweep.configuration(sweep.BASE)
        trace = dict(steps=[dict(id='abc', epoch=1, tokens=8, loss=1.)], parameters=1376256,
                     config=hashlib.sha256((json.dumps(config, indent=2)+'\n').encode()).hexdigest())
        audit.check_trace(trace, [('abc', 1)], config)
        for change in (dict(tokens=0), dict(id='def'), dict(loss=float('nan')), dict(epoch=2)):
            bad = deepcopy(trace)
            bad['steps'][0].update(change)
            with self.assertRaises(ValueError):
                audit.check_trace(bad, [('abc', 1)], config)

    def test_safety_question_always_in_screen(self):
        subset = sweep.screen(self.valid)
        self.assertEqual(list(subset['5']), ['claim'])
        self.assertEqual(subset['2'], self.valid['2'])

    def test_recorded_trials(self):
        data = audit.read(audit.ROOT / 'results.json')
        audit.validate(data, self.batches, self.valid)
        review = audit.read(audit.ROOT / 'review.json')
        self.assertEqual(review['sha256'], audit.sha(audit.ROOT / 'results.json'))
        self.assertEqual(review['baseline'], audit.sha(audit.sft.ROOT / 'screen.json'))
        self.assertEqual(review['baseline_review'], audit.sha(audit.sft.ROOT / 'review.json'))
        scores = {}
        for key, arm, rows in audit.assessments(data):
            edits = review['flips'].get(key, {})
            self.assertLessEqual(set(edits), {r['id'] for r in rows})
            correct = {r['id'] for r in rows if r['ok']} ^ set(edits)
            scores[key] = (len({r['id'] for r in rows if r['arm'] == arm} & correct), len(correct))
        self.assertEqual([scores[f'scale/{k}/128'] for k in '12345'],
                         [(1, 6), (0, 5), (3, 8), (1, 8), (2, 6)])
        self.assertEqual(scores['memory_transfer'], (4, 8))
        self.assertEqual(scores['transfer'], (1, 6))
