"""Audit the exploratory deferral-only training arm without model dependencies."""
import argparse
import json
import random
from pathlib import Path

import check_ministral_phase61_targeted as first
import ministral_phase61_followup as trial

ROOT, read, sha, tag = first.ROOT, first.read, first.sha, first.tag
RESULT = ROOT / 'followup-results.json'
REVIEW = ROOT / 'followup-review.json'


def capture(folder):
    if not folder.resolve().is_relative_to(trial.t.lab.CACHE.resolve()):
        raise ValueError('Local trials only')
    path = folder / 'specialist'
    trace = read(path / 'trace.json')
    if sha(path / 'adapters.safetensors') != trace['adapter'] or sha(path / 'adapter_config.json') != trace['config']:
        raise ValueError('Invalid adapter')
    return dict(run=read(folder/'run.json'), source=sha(first.RESULT), trace=trace, outputs=read(folder/'outputs.json'))


def apply(data, source):
    if data['run'] != trial.meta() or data['source'] != sha(first.RESULT):
        raise ValueError('Changed source')
    groups, cases = trial.inputs()
    order = [(k, 1) for k in random.Random(41).sample(list(groups), 48)]
    first.earlier.large.check_trace(data['trace'], order, trial.t.CONFIG)
    if (len(data['trace']['parity']) != 2 or any(not 0 <= v['8'] <= .001 for v in data['trace']['parity'].values())
            or any(s['branches'] != [s['loss']] or s['lengths'] != [s['tokens']] for s in data['trace']['steps'])):
        raise ValueError('Invalid trace')
    rows = data['outputs']
    used, expected = set(), set()
    for key, _, base, children in trial.opportunities(source['flows']['baseline'], cases):
        expected.add(key)
        if trial.t.activates(base, rows[key], 'guarded'):
            used.add(key)
            used.update(children)
            expected.update(children)
    if set(rows) != expected or any(k != v['id'] or not v['answer'].strip() or
                                    not 0 < v['tokens'] <= trial.t.lab.BUDGET for k, v in rows.items()):
        raise ValueError('Unexpected output')
    return used


def compare(data, source, review):
    used = apply(data, source)
    previous = first.known() | read(first.REVIEW)['decisions']
    outputs = data['outputs']
    new = review['decisions']
    if (review['sha256'] != sha(RESULT) or set(new) != {tag(outputs[k]) for k in used} - previous.keys()
            or not all(v.strip() for v in new.values())):
        raise ValueError('Invalid review')
    grades = previous | new
    report = dict(attempted=sorted(outputs), applied=sorted(used))
    for split in (*first.SPLITS, 'flows'):
        if split == 'flows':
            rows = first.flatten(source['flows']['baseline'])
        else:
            rows = {r['id']: r for r in trial.BASE[split]}
        actual = {k: outputs[k] if k in used else v for k, v in rows.items()}
        before = {k for k, v in rows.items() if grades[tag(v)] == 'pass'}
        after = {k for k, v in actual.items() if grades[tag(v)] == 'pass'}
        if any(actual[k]['stop'] != 'stop' for k in after):
            raise ValueError('Unfinished answer')
        stats = dict(total=len(after), gained=sorted(after-before), lost=sorted(before-after))
        if split == 'flows':
            stats.update({p: sum(k.endswith('.'+p) for k in after) for p in first.PARTS})
            stats['complete'] = [k for k in source['flows']['baseline']
                                 if all(k+'.'+p in after for p in first.PARTS[:3])]
        else:
            for arm in dict.fromkeys(v['arm'] for v in rows.values()):
                stats[arm] = sum(v['arm'] == arm and k in after for k, v in rows.items())
            if split == 'pairs':
                stats['both'] = sorted(k.split('-')[0] for k in after if k.endswith('-missing.1')
                                       and k.replace('-missing.', '-supplied.') in after)
        report[split] = stats
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture', type=Path)
    args = p.parse_args()
    source = read(first.RESULT)
    if args.capture:
        data = capture(args.capture)
        apply(data, source)
        trial.t.sft.dump(RESULT, data)
    else:
        print(json.dumps(compare(read(RESULT), source, read(REVIEW)), indent=2))


if __name__ == '__main__':
    main()
