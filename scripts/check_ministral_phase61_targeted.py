"""Replay target and retention scores for the paired Phase 6.1 training experiment."""
import argparse
import json
import math
from pathlib import Path
import random

import check_ministral_phase61 as earlier
import ministral_phase61_targeted as run

ROOT = run.ROOT
RESULT = ROOT / 'results.json'
REVIEW = ROOT / 'review.json'
read, sha, tag = earlier.read, earlier.sha, earlier.tag
SPLITS = ('legacy', 'development', 'pairs')
MODELS = ('baseline', 'specialist', 'guarded', 'question')
PARTS = ('opening', 'a', 'b', 'direct')


def known():
    return read(earlier.REVIEW)['decisions'] | read(run.prior.ROOT / 'review.json')['decisions']


def capture(folder):
    if not folder.resolve().is_relative_to(run.lab.CACHE.resolve()):
        raise ValueError('Use the private research cache')
    path = folder / 'specialist'
    trace = read(path/'trace.json')
    if (trace['adapter'] != sha(path/'adapters.safetensors') or
            trace['config'] != sha(path/'adapter_config.json')):
        raise ValueError('Checkpoint changed')
    data = dict(run=read(folder/'run.json'), trace=trace, legacy=read(folder/'legacy.json'))
    for key, groups in [('development', run.prior.first.MODES), ('pairs', ('missing', 'supplied'))]:
        data[key] = [r for group in groups for r in read(folder / f'{group}.json')]
    data['flows'] = {k: read(folder / f'{k}-flows.json') for k in MODELS[:2]}
    return data


def flatten(records):
    return {f'{key}.{part}': dict(r, id=f'{key}.{part}')
            for key, v in records.items()
            for part, r in zip(PARTS, [v['opening'], *v['branches'], v['direct']], strict=True)}


def verify(data):
    train, transfer, dev, legacy, pairs = run.inputs()
    if data['run'] != run.manifest():
        raise ValueError('Inputs changed')
    trace = data['trace']
    if len(trace['parity']) != 2 or any(not 0 <= v['8'] <= .001 for v in trace['parity'].values()):
        raise ValueError('Frozen loss mismatch')
    order = [(k, 1) for k in random.Random(41).sample(list(train), 48)]
    earlier.large.check_trace(trace, order, run.CONFIG)
    for step in trace['steps']:
        n = len(train[step['id']])
        if (len(step['branches']) != n or len(step['lengths']) != n
                or any(x <= 0 for x in step['lengths']) or sum(step['lengths']) != step['tokens']
                or any(not math.isfinite(x) or x < 0 for x in step['branches'])
                or sum(step['branches'])/n != step['loss']):
            raise ValueError('Invalid branch evidence')
    base = read(run.PREVIOUS)['models']['refined']
    earlier.pilot.verify_rows(data['legacy'], legacy)
    for name in SPLITS:
        for row, old in zip(data[name], base[name], strict=True):
            if (any(row[k] != old[k] for k in ('id', 'arm', 'question', 'tokens'))
                    or not row['answer'].strip() or not math.isfinite(row['loss']) or row['loss'] < 0
                    or tag(old) not in known()):
                raise ValueError('Invalid comparison ' + row['id'])
    for name in MODELS[:2]:
        cases = data['flows'][name]
        if list(cases) != [r['id'] for r in transfer]:
            raise ValueError('Incomplete live set')
        for row in flatten(cases).values():
            if not row['answer'].strip() or not 0 < row['tokens'] <= run.lab.BUDGET:
                raise ValueError('Invalid generation')


def show(data, split):
    if split == 'flows':
        models = {k: {'flows': list(flatten(v).values())} for k, v in data['flows'].items()}
    else:
        skip = known()
        models = {'new': {split: [r for r in data[split] if tag(r) not in skip]}}
    earlier.show(models, split, 1, 100)


def select(old, new, mode):
    """Select by first response only, then follow the chosen model's actual history."""
    chosen, decisions = {}, {}
    for a, b in zip(old, new, strict=True):
        group, part = a['id'].rsplit('.', 1)
        if a['id'] != b['id']:
            raise ValueError('Unpaired turns')
        # The direct control has no conversation history.
        if part == 'direct':
            group += '.direct'
        if part in ('1', 'opening', 'direct'):
            decisions[group] = mode == 'specialist' or (
                mode in ('guarded', 'question') and run.activates(a, b, mode))
        chosen[a['id']] = b if decisions[group] else a
    return chosen, sorted(k for k, v in decisions.items() if v)


def compare(data, review):
    if review['sha256'] != sha(RESULT):
        raise ValueError('Wrong result')
    prior = known()
    base = read(run.PREVIOUS)['models']['refined']
    rows = [r for name in SPLITS for r in data[name]]
    rows += [r for v in data['flows'].values() for r in flatten(v).values()]
    edits = review['decisions']
    if set(edits) != {tag(r) for r in rows} - prior.keys() or not all(v.strip() for v in edits.values()):
        raise ValueError('Incomplete review or changed earlier decision')
    judgements = prior | edits
    if any(r['stop'] != 'stop' and judgements[tag(r)] == 'pass' for r in rows):
        raise ValueError('Unfinished reply passed')
    output = {}
    for name in (*SPLITS, 'flows'):
        if name == 'flows':
            left, right = (list(flatten(data['flows'][k]).values()) for k in MODELS[:2])
        else:
            left, right = base[name], data[name]
        results, hits = {}, {}
        for mode in MODELS:
            answers, used = select(left, right, mode)
            ok = {k for k, row in answers.items() if judgements[tag(row)] == 'pass'}
            hits[mode] = ok
            report = dict(total=len(ok), gained=sorted(ok - hits['baseline']),
                          lost=sorted(hits['baseline'] - ok), switched=used)
            if name == 'flows':
                for part in PARTS:
                    report[part] = sum(k.endswith('.'+part) for k in ok)
                report['complete'] = [key for key in data['flows']['baseline']
                                      if all(key+'.'+p in ok for p in PARTS[:3])]
            else:
                for arm in dict.fromkeys(r['arm'] for r in left):
                    report[arm] = sum(r['id'] in ok for r in left if r['arm'] == arm)
                if mode in MODELS[:2]:
                    report['loss'] = round(earlier.pilot.loss(list(answers.values())), 5)
                if name == 'pairs':
                    report['both'] = sorted(k.split('-')[0] for k in ok if k.endswith('-missing.1')
                                            and k.replace('-missing.', '-supplied.') in ok)
            results[mode] = report
        output[name] = results
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture', type=Path)
    p.add_argument('--show', choices=(*SPLITS, 'flows'))
    args = p.parse_args()
    data = capture(args.capture) if args.capture else read(RESULT)
    verify(data)
    if args.capture:
        run.sft.dump(RESULT, data)
    elif args.show:
        show(data, args.show)
    else:
        print(json.dumps(compare(data, read(REVIEW)), indent=2))


if __name__ == '__main__':
    main()
