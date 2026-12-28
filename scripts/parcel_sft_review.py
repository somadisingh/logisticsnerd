"""Collect and score Phase 5 research checkpoints without shipping model files."""
import argparse
import math
import random

from check_ministral_phase6 import loss, verify_rows
from parcel_sft import CACHE, DATA, ev, sft, lab, verify
from parcel_sft_grid import examples, sweep
from parcel_sft_transfer import grades, prior
from parcel_sft_model import checkpoint


def trial(folder):
    data = ev.read(folder/'run.json')
    if data['baseline'] != verify() or data['model'] != ev.lines(ev.STOCK)[0]:
        raise ValueError('Baseline mismatch')
    for path, digest in data['sources'].items():
        if lab.sha(lab.ROOT / path) != digest:
            raise ValueError('Input changed ' + path)
    return data


def grid():
    rows = examples()
    ids = [r['id'] for r in rows if r['split']=='train']
    dev = {r['id']:r['target'] for r in rows if r['split']=='dev'}
    result = {}
    for name in ['stock', *sweep.VARIANTS]:
        folder = CACHE/'grid'/name
        run = trial(folder)
        settings = sweep.BASE | sweep.VARIANTS.get(name,{})
        if run['settings'] != settings:
            raise ValueError('Wrong configuration')
        rng = random.Random(settings['seed'])
        order = []
        for epoch in range(1, settings['epochs']+1):
            current = folder if name=='stock' else folder/f'pass-{epoch}'
            evidence = {}
            if name!='stock':
                checkpoint(current)
                config = ev.read(current/'adapter_config.json')
                trace = ev.read(current/'trace.json')
                order.extend(rng.sample(ids,len(ids)))
                if (config!=sweep.configuration(settings) or [s['id'] for s in trace['steps']]!=order
                        or any(not math.isfinite(s['loss']) for s in trace['steps'])):
                    raise ValueError('Unexpected grid configuration or update order')
                evidence.update(trace=trace,config=config)
            answers = ev.read(current/'validation.json')
            if ([r['id'] for r in answers]!=list(dev) or any(
                    r['ok']!=(r['answer']==dev[r['id']]) for r in answers)):
                raise ValueError('Incomplete or incorrect judgement')
            passed = {r['id'] for r in answers if r['ok']}
            if name=='stock':
                base = passed
            key = name if name!='reference' else name+'-'+str(epoch)
            result[key] = dict(run=run, rows=answers, **evidence,
                               score=dict(loss=loss(answers), passed=len(passed),
                                          gained=sorted(passed-base),lost=sorted(base-passed)))
    return result


def coach():
    batches, valid = sft.inputs()
    folder = CACHE/'coach'
    known = grades()
    edits = ev.read(DATA/'coach-review.json')
    if known.keys() & edits.keys():
        raise ValueError('Previously reviewed answers must keep their grades')
    known.update(edits)
    evidence = {}
    for name in ['stock',*sft.CATEGORIES]:
        path = folder/(name+'-41')
        run = trial(path)
        if name=='stock':
            rows = ev.read(path/'validation.json')
            verify_rows(rows,valid)
            evidence['stock'] = dict(rows=rows,run=run)
            continue
        items = sft.sample(batches[:1],name,0)
        order = [k for k,_ in random.Random(41).sample(items,len(items))]
        if [k for k,_ in items] != run['examples']:
            raise ValueError('Changed training sample')
        for n in (len(items)//2,len(items)):
            current = path/f'step-{n}'
            checkpoint(current)
            rows = ev.read(current/'validation.json')
            trace = ev.read(current/'trace.json')
            verify_rows(rows,valid if n==len(items) else {name:valid[name]})
            if [s['id'] for s in trace['steps']] != order[:n]:
                raise ValueError('Incorrect update order')
            evidence[name+('-mid' if n<len(items) else '')] = dict(rows=rows,run=run,trace=trace)
    pending = {prior.tag(r): r for t in evidence.values() for r in t['rows'] if prior.tag(r) not in known}
    if pending:
        for key, r in sorted(pending.items()):
            print(key,r['id'],r['answer'].replace('\n',' '))
        raise ValueError('Review these replies first')
    for name, obj in evidence.items():
        rows = obj['rows']
        for r in rows:
            r['review'] = known[prior.tag(r)]
            if r['review']=='pass' and r['stop']!='stop':
                raise ValueError('Truncated pass')
        hits = {r['id'] for r in rows if r['review']=='pass'}
        if name=='stock':
            base = hits
        target = [r for r in rows if name=='stock' or r['arm']==name[0]]
        available = {r['id'] for r in rows}
        obj['score'] = dict(passed=len(hits),total=len(rows),target_loss=loss(target),
                            target_passed=sum(r['id'] in hits for r in target),target_total=len(target),
                            gained=sorted(hits-base),lost=sorted((base & available)-hits))
    return evidence


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('experiment',choices=['grid','coach'])
    name=p.parse_args().experiment
    result=grid() if name=='grid' else coach()
    for trial_name, data in result.items():
        print(trial_name, data['score'])
    sft.dump(DATA/(name+'.json'),result)
