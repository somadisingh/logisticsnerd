"""Synthetic invariants for paired holdout inference and seed attribution."""
from itertools import product
from pathlib import Path
import sys
from unittest import TestCase

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from parcel16_stats import decompose, paired


def trial(groups):
    cases, before, after = [], {}, {}
    for family, changes in groups.items():
        for i, change in enumerate(changes):
            key = f'{family}-{i}'
            cases.append(dict(id=key, family=family))
            before[key] = 'passed' if change < 0 else 'withheld'
            after[key] = 'passed' if change > 0 else 'incorrect'
    return cases, before, after


class PairedTests(TestCase):
    def test_sign_flip_agrees_with_enumerating_whole_family_swaps(self):
        cases, before, after = trial(dict(a=[1, 1, 1], b=[-1], c=[1, -1], d=[1], e=[1, 1]))
        result = paired(cases, before, after)
        deltas = [3, -1, 0, 1, 2]
        self.assertEqual(result['family_deltas'], dict(zip('abcde', deltas)))
        self.assertEqual(result['n_cases'], 9)
        self.assertEqual(result['n_families'], 5)
        self.assertAlmostEqual(result['gain_pp'], 500 / 9)
        swaps = [sum(s*d for s, d in zip(signs, deltas))
                 for signs in product((-1, 1), repeat=len(deltas))]
        tail = sum(abs(v) >= 5 for v in swaps)
        self.assertEqual(result['sign_flip_p'], tail / len(swaps))
        self.assertEqual(result, paired(reversed(cases), before, after))

    def test_cluster_draws_use_resampled_denominator_and_reverse_direction(self):
        cases, before, after = trial(dict(a=[1, 0, 0, 0], b=[-1, -1]))
        result = paired(cases, before, after)
        self.assertAlmostEqual(result['gain_pp'], -100 / 6)
        self.assertEqual(result['bootstrap_95_pp'], [-100, 25])
        reverse = paired(cases, after, before)
        self.assertEqual(reverse['bootstrap_95_pp'], [-25, 100])
        self.assertEqual(reverse['gain_pp'], -result['gain_pp'])
        self.assertEqual(reverse['sign_flip_p'], result['sign_flip_p'])

    def test_related_cases_do_not_count_as_independent_evidence(self):
        result = paired(*trial(dict(a=[1] * 50)))
        self.assertEqual(result['gain_pp'], 100)
        self.assertEqual(result['sign_flip_p'], 1)
        self.assertEqual(result['bootstrap_95_pp'], [100, 100])
        result = paired(*trial(dict(a=[1, -1], b=[0])))
        self.assertEqual(result['sign_flip_p'], 1)
        self.assertEqual(result['bootstrap_95_pp'], [0, 0])

    def test_rejects_empty_or_unpaired_runs(self):
        cases, before, after = trial(dict(a=[1]))
        for args in [([], {}, {}), (cases * 2, before, after), (cases, {}, after),
                     (cases, before, {}), (cases, before, dict(after, extra='passed')),
                     (cases, {'a-0': None}, after)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                paired(*args)


class SeedTests(TestCase):
    def test_known_additive_effects_plus_interaction(self):
        result = decompose([[7, 7, 10], [6, 10, 11], [8, 10, 12]])
        self.assertEqual(result['grand_mean'], 9)
        self.assertEqual(result['init_means'], [8, 9, 10])
        self.assertEqual(result['order_means'], [7, 9, 11])
        self.assertEqual(result['ss'], dict(init=6, order=24, interaction=4))
        self.assertEqual(result['total_ss'], 34)
        for effect, ss in result['ss'].items():
            self.assertAlmostEqual(result['shares'][effect], ss / 34)

    def test_interaction_only_and_constant_counts(self):
        result = decompose([[1, 0, 0], [0, 1, 0], [0, 0, 1]])
        self.assertEqual(result['ss'], dict(init=0, order=0, interaction=2))
        self.assertEqual(result['shares']['interaction'], 1)
        result = decompose([[42] * 3] * 3)
        self.assertEqual(result['total_ss'], 0)
        self.assertEqual(result['shares'], dict(init=0, order=0, interaction=0))

    def test_rejects_incomplete_grid_or_bad_pass_count(self):
        for grid in ([], [[1] * 3] * 2, [[1] * 3, [2], [3] * 3],
                     [[1, -1, 0]] * 3, [[1, True, 0]] * 3, [[1, 0.2, 0]] * 3):
            with self.subTest(grid=grid), self.assertRaises(ValueError):
                decompose(grid)
