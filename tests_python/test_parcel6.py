"""CPU-only checks for the frozen preference comparison."""
from collections import Counter
from copy import deepcopy
import json
import math
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))

from parcel6_model import ARMS, CONTROL, RUNS, route, selector_mode
from parcel6_monitor import training
from parcel6_pairs import build
from parcel6_review import verify
from parcel6_train import REPORT, digest, margin, pack, schedule


class Scores:
    """Single-row stand-in for the two-column MLX inputs to margin."""
    def __init__(self, x, y):
        self.values = (x, y)

    def __sub__(self, other):
        return Scores(*(x-y for x, y in zip(self.values, other.values)))

    def __truediv__(self, other):
        return Scores(*(x/y for x, y in zip(self.values, other.values)))

    def __getitem__(self, index):
        return self.values[index[1]]


class Preferences(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = build()
        cls.lock = json.loads((REPORT/'training-lock.json').read_text())

    def test_review_is_bound_to_order_and_full_content(self):
        self.assertEqual(verify(self.rows)['sha256'], self.lock['pairs'])
        for mutation in ('reorder', 'prompt', 'duplicate', 'reverse'):
            rows = deepcopy(self.rows)
            if mutation == 'reorder':
                rows.reverse()
            elif mutation == 'prompt':
                rows[-1]['prompt'] += ' '
            elif mutation == 'duplicate':
                rows[1] = rows[0]
            else:
                rows[0]['chosen'], rows[0]['rejected'] = rows[0]['rejected'], rows[0]['chosen']
            with self.assertRaises(ValueError):
                verify(rows)

    def test_no_pair_reuse_or_review_only_training(self):
        eligible = [r for r in self.rows if r['task'] == 'coverage']
        groups = schedule(eligible)
        self.assertEqual(groups, self.lock['order'])
        self.assertEqual(digest(eligible), self.lock['training'])
        self.assertCountEqual([k for g in groups for k in g], [r['id'] for r in eligible])
        self.assertEqual(Counter(map(len, groups)), {6: 86, 4: 1})

    def test_masked_logits_predict_only_the_next_completion_tokens(self):
        examples = [([11, 12, 13, 14, 15, 2], 3), ([21, 22, 2], 1)]
        tokens, pos, labels, masks = pack(examples)
        for i, (ids, start) in enumerate(examples):
            self.assertEqual(tokens[i][:len(ids)-1], ids[:-1])
            actual = [(p, v) for p, v, keep in zip(pos[i], labels[i], masks[i]) if keep]
            self.assertEqual(actual, list(enumerate(ids[start:], start-1)))

    def test_dpo_reference_and_simpo_normalization(self):
        initial, counts = Scores(-3, -8), Scores(2, 4)
        self.assertAlmostEqual(margin('dpo', initial, counts, initial), 0.)
        self.assertAlmostEqual(margin('dpo', Scores(-1, -8), counts, initial), .2)
        self.assertAlmostEqual(margin('simpo', initial, counts, None), .5)
        self.assertAlmostEqual(margin('simpo', Scores(-6, -8), Scores(4, 4), None), .5)
        with self.assertRaises(ValueError):
            margin('unknown', initial, counts, initial)

    def test_task_routing_is_identical_for_control_and_candidates(self):
        for mode in (CONTROL, *ARMS):
            for stage in ('coverage', 'reference_review', 'stock'):
                self.assertEqual(route(selector_mode(mode), stage), 'coverage' if stage == 'coverage' else 'stock')
        self.assertEqual(route(selector_mode('split'), 'reference_review'), 'reference')
        self.assertEqual(len(set(RUNS)), len(RUNS))

    def test_both_traces_cover_every_update(self):
        runs = json.loads((REPORT/'training.json').read_text())['runs']
        for mode in ARMS:
            run = runs[mode]
            self.assertEqual(run['initial'], self.lock['weights'])
            self.assertEqual([s['pairs'] for s in run['steps']], list(map(len, self.lock['order'])))
            self.assertTrue(all(math.isfinite(s['loss']) and 0 < s['update_norm'] < math.inf for s in run['steps']))
        self.assertAlmostEqual(runs['dpo']['steps'][0]['loss'], math.log(2), places=6)

    def test_progress_does_not_confuse_reference_and_updates(self):
        p = training(['Frozen 109 log probabilities 10 / 87'], 87)
        self.assertEqual(p['Reference'], '10 / 87')
        self.assertEqual(p['DPO'], 'queued')
