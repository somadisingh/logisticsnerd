"""Verify the local Phase 6 screen and rebuild its paired score table without MLX."""
import argparse
import json
import math
from pathlib import Path
import random

import ministral_phase6 as sft

read = sft.ev.read
sha = sft.lab.sha


def verify_rows(rows, valid):
    expected = [(f'{name}.{i}', arm, question, patterns)
                for arm, cases in valid.items() for name, turns in cases.items()
                for i, (question, _, patterns) in enumerate(turns, 1)]
    if len(rows) != len(expected):
        raise ValueError('Incomplete validation run')
    for r, (key, arm, q, patterns) in zip(rows, expected):
        if (r['id'] != key or r['arm'] != arm or r['question'] != q or
                r['tokens'] <= 0 or r['loss'] < 0 or not math.isfinite(r['loss']) or
                r['ok'] != sft.passed(r['answer'], r['stop'], patterns)):
            raise ValueError(f'Invalid validation record {key}')


def capture(folder, valid, arms):
    """Collect traces and validation transcripts only. Never copy model tensors."""
    if not folder.resolve().is_relative_to(sft.lab.CACHE.resolve()):
        raise ValueError('Expected a private local run')
    stock = folder / 'stock.json'
    data = {'stock': read(stock if stock.exists() else folder / 'stock/validation.json')}
    verify_rows(data['stock'], valid)
    for arm in arms:
        run = read(folder / arm / 'run.json')
        data[arm] = dict(run=run)
        for step in (12, 24):
            path = folder / arm / f'step-{step}'
            trace = read(path / 'trace.json')
            if (trace['adapter'] != sha(path / 'adapters.safetensors') or
                    trace['config'] != sha(path / 'adapter_config.json')):
                raise ValueError('Changed adapter')
            data[arm][str(step)] = dict(trace=trace, config=read(path / 'adapter_config.json'),
                                        rows=read(path / 'validation.json'))
    return data


def verify(data, batches, valid, arms, rate):
    verify_rows(data['stock'], valid)
    for arm in arms:
        run = data[arm]['run']
        if (run['settings'] != dict(arm=arm, seed=41, rank=8, layers=8, dropout=0.,
                                     epochs=1, limit=24, rate=rate) or
                run['validation'] != sha(sft.VALID) or run['script'] != sha(Path(sft.__file__)) or
                run['model'] != sft.ev.lines(sft.ev.STOCK)[0] or
                run['seed_manifest'] != sha(sft.pool.seed.ROOT / 'manifest.json') or
                run['expansion_manifest'] != sha(sft.pool.ROOT / 'manifest.json')):
            raise ValueError('Screen settings or inputs changed')
        order = [k for k, _ in random.Random(41).sample(sft.sample(batches, arm, 24), 24)]
        for step in (12, 24):
            checkpoint = data[arm][str(step)]
            trace = checkpoint['trace']
            if (checkpoint['config'] != sft.lab.CONFIG or trace['parameters'] != 1376256 or
                    [r['id'] for r in trace['steps']] != order[:step] or
                    any(r['epoch'] != 1 or r['tokens'] <= 0 or not math.isfinite(r['loss'])
                        for r in trace['steps'])):
                raise ValueError('Unexpected checkpoint or example order')
            verify_rows(checkpoint['rows'], valid if step == 24 else {arm: valid[arm]})
        if data[arm]['12']['trace']['steps'] != data[arm]['24']['trace']['steps'][:12]:
            raise ValueError('Mismatched training traces')


def loss(rows):
    return sum(r['loss']*r['tokens'] for r in rows)/sum(r['tokens'] for r in rows)


def compare(data, review, arms=sft.CATEGORIES, blocked=()):
    def passes(key, rows):
        flags = {r['id'] for r in rows if r['ok']}
        edits = review.get(key, {})
        if not set(edits) <= {r['id'] for r in rows} or not all(edits.values()):
            raise ValueError(f'Invalid adjudication for {key}')
        return flags.symmetric_difference(edits)
    stock = data['stock']
    baseline = passes('stock', stock)
    result = {}
    for arm in arms:
        reference = [r for r in stock if r['arm'] == arm]
        target = {r['id'] for r in reference}
        mid = data[arm]['12']['rows']
        final = data[arm]['24']['rows']
        correct = passes(arm, final)
        after = loss([r for r in final if r['arm'] == arm])
        result[arm] = dict(target_loss=[round(n, 4) for n in (loss(reference), loss(mid), after)],
                           target_hits=[len(baseline & target), len(passes(arm+'-12', mid)),
                                        len(correct & target)],
                           total=[len(baseline), len(correct)], gains=sorted(correct-baseline),
                           losses=sorted(baseline-correct),
                           replicate=(arm not in blocked and after < loss(reference) and not baseline-correct and
                                      len(correct & target) > len(baseline & target)))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path)
    parser.add_argument('--low-rate', action='store_true', help='Check the paired SFT-1 rate trial')
    args = parser.parse_args()
    arms = ['1'] if args.low_rate else list(sft.CATEGORIES)
    rate = 5e-6 if args.low_rate else 2e-5
    prefix = 'low-rate-' if args.low_rate else ''
    batches, valid = sft.inputs()
    path = sft.ROOT / (prefix + 'screen.json')
    if args.capture:
        data = capture(args.capture, valid, arms)
        verify(data, batches, valid, arms, rate)
        sft.dump(path, data)
        return
    review = read(sft.ROOT / (prefix + 'review.json'))
    if review['sha256'] != sha(path):
        raise ValueError('Review belongs to another run')
    data = read(path)
    verify(data, batches, valid, arms, rate)
    print(json.dumps(compare(data, review['flips'], arms, review.get('block', {})), indent=2))


if __name__ == '__main__':
    main()
