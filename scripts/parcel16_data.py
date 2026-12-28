"""Build and audit the offline Phase 5 coverage supervision, without loading any weights."""
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path
import re
import subprocess
import sys

from parcel16_train import DATA, OLD, digest, ev, examples, lab, sft, verify
from parcel_sft_eval import BENCH, digest as key_digest

sys.path.insert(0, str(lab.ROOT))
from logistics_persistence.semantics.planner import (Access, Selection, describe, offer, resolve)

HERE = Path(__file__).resolve().parent
CASES = HERE / 'parcel-sft16-cases.py'
MATERIALIZER = HERE / 'parcel16-inventory.mjs'
FIXTURE = lab.ROOT / 'supabase/demo/parcels.sql'
THROUGH = date(2026, 12, 18)


def catalog():
    text = FIXTURE.read_text().replace(' AS destination,',' AS city,')
    return {dim:re.findall("'([^']+)'", raw) for raw, dim in re.findall(
        r'\(ARRAY\[([^]]+)\]\)\[\w+\+1\] AS (\w+)', text)}


def source_rows():
    base = catalog()
    if len(base) != 5:
        raise ValueError('Missing catalog')
    for source in ('carrier','freight','parties'):
        for family, members in ev.read(DATA / (source+'.json')).items():
            for i,row in enumerate(members):
                key = f'{family}-{i}'
                if source != 'parties':
                    q, span, label, status, rank, names = row
                    yield key,q,span,label,status,rank,names,base
                    continue
                q, span, status, rank, names = row
                # The exact same question and span are independently valid and invalid
                # in two different workspaces. Omit one entire entry, never edit a binding.
                full = {k:list(v) for k,v in base.items()}
                for name,dim in names.items():
                    if name not in full[dim]:
                        full[dim].append(name)
                choices = [n for n in names if not any(c.isdigit() for c in n)]
                missing = choices[i % len(choices)]
                limited = {k:[n for n in v if n != missing] for k,v in full.items()}
                yield key+'-full',q,span,'available',status,rank,names,full
                yield key+'-partial',q,span,'unknown name',status,rank,{n:d for n,d in names.items() if n!=missing},limited


def materialize():
    requests = []
    for key,q,span,label,status,rank,names,entries in source_rows():
        prior = None
        if key.startswith('identity-edits-'):
            start = offer('Count completed deliveries.', entries, Access(), THROUGH)
            prior = resolve(start, Selection(measure='count_deliveries', calendar='default',
                            group_by='carrier' if '-3-' in key else 'none', status='all', rank='none'),
                            THROUGH, Access())
        spec = offer(q, entries, Access(), THROUGH, prior)
        actual = {n:next(iter(v)) for n,v in spec.bindings.items() if n in sum(entries.values(),[])}
        if spec.unbound or names!=actual or len(spec.schema()['anyOf'])<=1:
            raise ValueError((key, actual, names, spec.unbound))
        # Prefer the full status/rank grammar, when permitted. The coverage message
        # is invariant to output unit. Only the allowed completion schema can vary.
        outcomes = spec.outcomes()
        options = {m for v in spec.variants() if 'status' in v['properties']
                   for m in v['properties']['measure']['enum']}
        output = ('continue previous request' if prior else
                  next((unit for unit, measures in outcomes.items() if options.intersection(measures)),
                       next(iter(outcomes))))
        context = dict(input=spec.message(q,describe(prior)), schema=spec.schema(), outcomes=outcomes)
        requests.append(dict(id=key,offer=context,inspect=span,amend=bool(prior),output=output,
                             target=dict(coverage=label,status=status,rank=rank)))
    rows = json.loads(subprocess.check_output(['node', MATERIALIZER],input=json.dumps(requests).encode()))
    if len(rows)!=len(requests) or len(set(r['id'] for r in rows))!=len(rows) or len(
            set(r['user'] for r in rows))!=len(rows):
        raise ValueError('Non-unique or missing model inputs')
    return rows


def history():
    past = [q for name in ('regression','application','fresh')
            for c in ev.read(OLD/'evaluation'/(name+'.json')) for q in c['turns']]
    for base in (sft.pool.seed.ROOT, sft.pool.ROOT):
        past.extend(q for path in base.glob('*.jsonl') for r in ev.lines(path) for q, _ in r['turns'])
    return past + [json.loads(r['user'])['question'] for r in examples()]


def overlap(rows, previous):
    prior = [ev.words(q) for q in set(previous)]
    closest = 0
    for key,q in rows.items():
        words = ev.words(q)
        for other in prior:
            if min(len(words),len(other)) < closest*max(len(words),len(other)):
                continue
            common = len(words & other)
            score = common / (len(words)+len(other)-common)
            if score >= .8:
                raise ValueError('Cross-split overlap at ' + key)
            closest = max(closest, score)
    return closest


def build():
    rows = materialize()
    q = {r['id']:json.loads(r['user'])['question'] for r in rows}
    fresh = BENCH['generated'](CASES.name)
    unseen = {f"{c['id']}.{i}":u for c in fresh for i,u in enumerate(c['turns'])}
    previous = history()
    counts = {k:Counter(r['target'][k] for r in rows) for k in ('coverage','rank','status')}
    if counts['coverage']!={'available':96,'missing data':48,'unknown name':48} or len(set(q.values()))!=144:
        raise ValueError('Invalid composition')
    if Counter(Counter(q.values()).values())!={1:96,2:48}:
        raise ValueError('Unexpected shared question')
    files = [Path(__file__), CASES, MATERIALIZER, FIXTURE, DATA/'protocol.md',
             *[DATA/(s+ext) for s in ('freight','carrier','parties') for ext in ('.json','.md')]]
    lock = dict(baseline=verify(), examples=digest(rows), cases=key_digest(fresh), counts=counts,
                prior_turns=len(previous), unique_training_questions=len(set(q.values())),
                max_train_prior=overlap(q,previous), max_test_train=overlap(unseen,q.values()),
                max_test_prior=overlap(unseen,previous),
                sources={str(f.relative_to(lab.ROOT)):lab.sha(f) for f in files})
    if 'lock' in sys.argv:
        sft.dump(DATA/'training.json',rows)
        sft.dump(DATA/'training-lock.json',lock)
    print({k:v for k,v in lock.items() if k!='sources'})


if __name__=='__main__':
    build()
