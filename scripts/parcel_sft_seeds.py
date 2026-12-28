"""Compare only byte-identical inventory requests. Ignore differences in downstream prompts."""
from collections import Counter
import json
from parcel_sft_eval import DATA, FOLDER, ev, sft


def analyze():
    comparison = ev.read(DATA/'comparison.json')
    tasks = {}
    for name, report in comparison['fresh'].items():
        calls = ev.lines(FOLDER/f'fresh-{name}'/'calls.jsonl')
        index = {}
        for call in calls:
            if call['coverage']:
                if index.setdefault(call['digest'], call['decision']) != call['decision']:
                    raise ValueError('Non-repeatable decision within run')
        tasks[name] = index
    common = set.intersection(*(set(v) for v in tasks.values()))
    seeds = ('primary','seed73','seed109')
    counts = {n:{f:Counter(results[k][f] for k in common) for f in ('coverage','status','rank')}
              for n,results in tasks.items()}
    changes = {k:{n:tasks[n][k] for n in tasks} for k in sorted(common)
               if any(tasks[n][k] != tasks[seeds[0]][k] for n in seeds[1:])}
    fields = {f:sum(len({v[n][f] for n in seeds})>1 for v in changes.values())
              for f in ('coverage','status','rank')}
    train = [r for group in ev.read(DATA/'inventory.json')['train'].values() for r in group]
    grid = ev.read(DATA/'grid.json')
    order = [[s['id'] for s in grid[key]['trace']['steps']] for key in ('reference-1','seed73','seed109')]
    if not all(sorted(t)==sorted(order[0]) for t in order):
        raise ValueError('Different training sets')
    return dict(training=Counter(r[2] for r in train),distinct_training_orders=len({tuple(t) for t in order}),
                unique={n:len(rows) for n,rows in tasks.items()},common=len(common),counts=counts,
                differing=len(changes),by_field=fields,changes=changes)


if __name__ == '__main__':
    results = analyze()
    sft.dump(DATA/'seeds.json',results)
    print(json.dumps({k:v for k,v in results.items() if k!='changes'}))
