"""Recheck the matched-budget Phase 6.1 comparison using recorded evidence."""
import argparse
import json
import math
from pathlib import Path
import random

import check_ministral_phase61 as prev
import ministral_phase61_refine as run

read, sha, tag = prev.read, prev.sha, prev.tag
ROOT = run.ROOT
RESULT = ROOT / 'results.json'
REVIEW = ROOT / 'review.json'
SPLITS = ('legacy', 'development', 'pairs')


def capture(folder):
    folder = folder.resolve()
    if not folder.is_relative_to(run.lab.CACHE.resolve()):
        raise ValueError('Use a local research trial')
    models = {}
    for size, name in [('24', 'midpoint'), ('48', 'refined')]:
        path = folder / size / 'pass-1'
        trace = read(path / 'trace.json')
        if (sha(path / 'adapters.safetensors') != trace['adapter'] or
                sha(path / 'adapter_config.json') != trace['config']):
            raise ValueError('Adapter changed')
        models[name] = dict(trace=trace, legacy=read(folder / f'{size}-legacy.json'),
                            screen=read(path / 'validation.json'))
    for key, groups in [('development', run.first.MODES), ('pairs', ('missing', 'supplied'))]:
        models['refined'][key] = [r for group in groups for r in read(folder / f'48-{group}.json')]
    for name in ('stock', 'rebuilt'):
        models[name] = dict(pairs=read(folder / f'{name}-pairs.json'))
    return dict(run=read(folder / 'run.json'), parity=read(folder / 'parity.json'), models=models)


def combined(data):
    old = read(run.PRIOR)['models']
    models = {name: value.copy() for name, value in data['models'].items()}
    for source, dest in [('stock', 'stock'), ('original', 'original'), ('48', 'rebuilt')]:
        models.setdefault(dest, {}).update({k: old[source][k] for k in ('legacy', 'development')})
    return models


def verify(data):
    train, dev, valid, pairs = run.audit()
    if data['run'] != run.manifest() or sha(run.PRIOR) != read(prev.REVIEW)['sha256']:
        raise ValueError('Run inputs changed')
    if len(data['parity']) != 2 or any(not 0 <= v['8'] <= .001 for v in data['parity'].values()):
        raise ValueError('Loss parity failed')
    m = data['models']
    if set(m) != {'refined', 'midpoint', 'stock', 'rebuilt'}:
        raise ValueError('Missing model')
    order = [(key, 1) for key, _ in random.Random(41).sample(train, 48)]
    prior = read(run.PRIOR)['models']['48']['trace']['steps']
    steps = m['refined']['trace']['steps']
    if (sum(r['tokens'] for r in steps) != 1200 or sum(r['tokens'] for r in prior) != 1200
            or [r['id'] for r in steps] != [r['id'] for r in prior]
            or steps[:24] != m['midpoint']['trace']['steps']):
        raise ValueError('Budget, order or midpoint mismatch')
    for name, n in [('midpoint', 24), ('refined', 48)]:
        entry = m[name]
        prev.large.check_trace(entry['trace'], order[:n], run.first.study.configuration(run.first.study.BASE))
        if entry['trace']['settings'] != run.first.study.BASE:
            raise ValueError('Training settings changed')
        prev.pilot.verify_rows(entry['legacy'], valid)
        if [r for r in entry['legacy'] if r['arm'] == '2' or r['id'] == 'claim.1'] != entry['screen']:
            raise ValueError('Reload mismatch')
    models = combined(data)
    for split, suite in [('development', dev), ('pairs', pairs)]:
        for name in (('refined',) if split == 'development' else ('stock', 'rebuilt', 'refined')):
            for row, (key, (mode, q, _)) in zip(m[name][split], run.ev.criteria(suite).items(), strict=True):
                if ((row['id'], row['arm'], row['question']) != (key, mode, q)
                        or not row['answer'].strip() or not math.isfinite(row['loss'])
                        or row['loss'] < 0 or row['tokens'] <= 0 or 'ok' in row):
                    raise ValueError('Bad response ' + key)
    for split in SPLITS:
        for name, entry in models.items():
            if split in entry and [r['tokens'] for r in entry[split]] != [r['tokens'] for r in models['stock'][split]]:
                raise ValueError('Reference tokens differ')


def compare(data, review):
    if review['sha256'] != sha(RESULT):
        raise ValueError('Review belongs to another result')
    previous = read(prev.REVIEW)
    known = previous['decisions']
    rows = [r for model in data['models'].values() for split in SPLITS for r in model.get(split, [])]
    new = review['decisions']
    if set(new) != {tag(r) for r in rows} - known.keys() or not all(v.strip() for v in new.values()):
        raise ValueError('Incomplete review or changed prior decision')
    decisions = known | new
    extra = set(previous['exploratory']['also_credit']) | set(review['also_credit'])
    allowed = {tag(r) for r in rows if r['arm'] == 'ask' and tag(r) in new and decisions[tag(r)] != 'pass'}
    if not set(review['also_credit']) <= allowed:
        raise ValueError('Unmatched sensitivity decision')
    stats = {}
    for split in SPLITS:
        section, passed = {}, {}
        for name, entry in combined(data).items():
            if split not in entry:
                continue
            subset = entry[split]
            ok = {r['id'] for r in subset if decisions[tag(r)] == 'pass'}
            if any(r['stop'] != 'stop' and r['id'] in ok for r in subset):
                raise ValueError('Passed unfinished answer')
            passed[name] = ok
            result = {}
            for arm in ['total', *dict.fromkeys(r['arm'] for r in subset)]:
                selected = [r for r in subset if arm == 'total' or r['arm'] == arm]
                result[arm] = dict(correct=sum(r['id'] in ok for r in selected), count=len(selected),
                                   loss=round(prev.pilot.loss(selected), 5),
                                   questions=sum('?' in r['answer'] for r in selected))
            if split == 'development':
                result['relaxed_ask'] = result['ask']['correct'] + sum(tag(r) in extra for r in subset)
            if split == 'pairs':
                result['both'] = sorted(k.split('-')[0] for k in ok if k.endswith('-missing.1')
                                        and k.replace('-missing.', '-supplied.') in ok)
            section[name] = result
        for other in ('stock', 'rebuilt'):
            section['refined']['vs_'+other] = dict(gained=sorted(passed['refined'] - passed[other]),
                                                   lost=sorted(passed[other] - passed['refined']))
        stats[split] = section
    return stats


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture', type=Path)
    p.add_argument('--show', choices=SPLITS)
    args = p.parse_args()
    data = capture(args.capture) if args.capture else read(RESULT)
    verify(data)
    if args.capture:
        run.sft.dump(RESULT, data)
    elif args.show:
        prev.show(data['models'], args.show, 1, 60)
    else:
        print(json.dumps(compare(data, read(REVIEW)), indent=2))


if __name__ == '__main__':
    main()
