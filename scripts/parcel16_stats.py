"""Paired holdout comparisons and descriptive seed variation for Phase 5."""
from collections import Counter
from random import Random
from statistics import quantiles

_BOOTSTRAP_DRAWS = 20_000
_BOOTSTRAP_SEED = 0


def _sign_flip_p(deltas):
    """Count equally likely within-family label swaps, including ties and zeroes."""
    observed = abs(sum(deltas))
    ways = Counter({0: 1})
    for delta in deltas:
        updated = Counter()
        for previous, count in ways.items():
            updated[previous + delta] += count
            updated[previous - delta] += count
        ways = updated
    return sum(n for total, n in ways.items() if abs(total) >= observed) / (2 ** len(deltas))


def paired(cases, reference, outcomes):
    """Measure the change in case pass rate in percentage points.

    The exact two-sided test assumes independent swaps of model labels across
    families under the null. The 95% percentile bootstrap draws whole families
    with replacement and recomputes the rate using each draw's actual case count.
    Both procedures keep related questions together. The interval is exploratory
    with few, deliberately authored families. It describes sensitivity to family
    mix and excludes training-seed uncertainty and multiple-comparison adjustment.
    """
    sizes = Counter()
    deltas = Counter()
    seen = set()
    for case in cases:
        key, family = case['id'], case['family']
        if key in seen or key not in reference or key not in outcomes:
            raise ValueError('Duplicate or missing paired case ID')
        seen.add(key)
        if not isinstance(family, str) or not family:
            raise ValueError('Expected a named case family')
        before, after = reference[key], outcomes[key]
        if not isinstance(before, str) or not isinstance(after, str):
            raise ValueError('Expected string outcomes')
        sizes[family] += 1
        deltas[family] += (after == 'passed') - (before == 'passed')
    if not seen or seen != reference.keys() or seen != outcomes.keys():
        raise ValueError('Expected the same nonempty case IDs in both runs')

    # Sorting makes the bootstrap reproducible even if case order changes.
    clusters = [(deltas[k], sizes[k]) for k in sorted(sizes)]
    rng = Random(_BOOTSTRAP_SEED)
    samples = []
    for _ in range(_BOOTSTRAP_DRAWS):
        draw = rng.choices(clusters, k=len(clusters))
        change, count = zip(*draw)
        samples.append(100 * sum(change) / sum(count))
    cuts = quantiles(samples, n=40, method='inclusive')
    return dict(gain_pp=100 * sum(deltas.values()) / len(seen),
                sign_flip_p=_sign_flip_p(list(deltas.values())),
                bootstrap_95_pp=[cuts[0], cuts[-1]],
                n_cases=len(seen), n_families=len(sizes), family_deltas=dict(deltas),
                bootstrap_draws=_BOOTSTRAP_DRAWS, bootstrap_seed=_BOOTSTRAP_SEED)


def decompose(matrix):
    """Partition the corrected sum of squares of a balanced 3 x 3 pass-count grid.

    Rows index initialization and columns index example order. There is one run
    per cell, so interaction includes any residual run noise. Shares describe
    this grid only and are all zero when there is no variation to attribute.
    """
    if len(matrix) != 3 or any(len(row) != 3 for row in matrix):
        raise ValueError('Expected three initialization seeds by three order seeds')
    if any(type(value) is not int or value < 0 for row in matrix for value in row):
        raise ValueError('Expected nonnegative integer pass counts')

    rows = list(map(sum, matrix))
    columns = list(map(sum, zip(*matrix)))
    total = sum(rows)
    n = len(rows) * len(columns)
    # Scale all sums of squares by n to keep the calculation exact for counts.
    total_scaled = n * sum(x*x for row in matrix for x in row) - total**2
    scaled = dict(init=len(rows) * sum(x*x for x in rows) - total**2,
                  order=len(columns) * sum(x*x for x in columns) - total**2)
    scaled['interaction'] = total_scaled - sum(scaled.values())
    return dict(grand_mean=total / n,
                init_means=[x / len(columns) for x in rows],
                order_means=[x / len(rows) for x in columns],
                ss={k: v / n for k, v in scaled.items()}, total_ss=total_scaled / n,
                shares={k: v / total_scaled if total_scaled else 0.0 for k, v in scaled.items()})
