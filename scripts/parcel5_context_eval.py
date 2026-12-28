"""Isolated application comparison using sealed inputs, live adapters and verified stock replay."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import sys

import parcel5_context_holdout as holdout
import parcel5_context_train as training
from parcel5_context_model import FOLDER, OLD, NEW, PATHS, stage, adapted, responses
from parcel5_context_regression import REPORT, trial, save, digest, checkpoint, ev, lab
from parcel_dialogue_train import HERE
from parcel_sft_score import audit_calls

DRIVER='scripts/parcel5_context_model.py'
MODES=('stock',*OLD,*NEW)
RUNS=[('fresh',m) for m in MODES]+[('regression',m) for m in NEW]


def lock():
    holdout.check()
    old=trial.grid()
    new=training.grid()
    if old!=ev.read(trial.DATA/'grid.json') or new!=ev.read(REPORT/'grid.json'):
        raise ValueError('Model grid mismatch')
    files=[Path(__file__),lab.ROOT/DRIVER,HERE/'parcel5_context_score.py',HERE/'parcel_sft_eval.py',
           HERE/'parcel_sft_score.py',HERE/'parcel16_batch_score.py',HERE/'parcel16_model.py',
           HERE/'parcel16_stats.py',HERE/'evaluate-semantics.mjs',HERE/'parcel-sft.sh',
           HERE/'parcel_sft_model.py',HERE/'check-semantics.py',trial.prior.ARCHIVE,
           REPORT/'training-lock.json',REPORT/'holdout-lock.json',REPORT/'grid.json',
           REPORT/'protocol.md',REPORT/'regression-lock.json']
    plan=dict(baseline=trial.verify(),runs=RUNS,primary='joint41',
              checkpoints={m:(old|new)[m]['weights'] for m in PATHS},
              sources={str(p.relative_to(lab.ROOT)):lab.sha(p) for p in files})
    save(REPORT/'evaluation-lock.json',plan)
    return plan


def check():
    holdout.check()
    plan=ev.read(REPORT/'evaluation-lock.json')
    if (trial.verify()!=plan['baseline'] or digest(RUNS)!=digest(plan['runs']) or
            any(lab.sha(lab.ROOT/f)!=v for f,v in plan['sources'].items())):
        raise ValueError('Evaluation inputs changed')
    return plan


def task_schema(kind,actual,expected):
    if actual==expected:
        return True
    if kind!='coverage':
        return False
    # The same frozen inventory prompt restricts both fields together when
    # the selected operation does not summarize a population.
    restricted=deepcopy(expected)
    for field in ('rank','status'):
        spec=restricted['properties'][field]
        spec['enum']=spec['enum'][:1]
    return actual==restricted


def verify_calls(calls,mode,cache,tasks):
    """Detect stock decisions substituted into adapted stages, even with a matching digest."""
    for c in calls:
        kind=c['stage']
        if kind not in ('stock','coverage','reference_review') or c['coverage']!=(kind=='coverage'):
            raise ValueError('Unknown model stage')
        if stage(c.get('schema',{}))!=kind:
            raise ValueError('Recorded task does not match grammar')
        if kind!='stock':
            prompt,schema=tasks[kind]
            if (c['prompt']!=prompt or not task_schema(kind,c['schema'],schema) or 'decision' not in c):
                raise ValueError('Task differs from supervised input')
        elif {'relation','coverage'} & set(c.get('decision',{})) and 'schema' not in c:
            raise ValueError('Missing task grammar')
        if 'schema' in c:
            fields=c['schema']['properties']
            decision=c.get('decision',{})
            if fields.keys()!=decision.keys() or any(decision[k] not in spec['enum'] for k,spec in fields.items()):
                raise ValueError('Decision outside the request grammar')
        source=c['source']
        if source not in ('adapted','stock','recorded') or (source=='adapted')!=adapted(mode,kind):
            raise ValueError('Wrong model stage')
        if source=='recorded' and (c['digest'] not in cache or cache[c['digest']]!=c['decision']):
            raise ValueError('Unexpected replay')
    if not any(c['coverage'] for c in calls):
        raise ValueError('No coverage calls')


def audit(suite,mode):
    plan=check()
    if (suite,mode) not in RUNS:
        raise ValueError('Unregistered evaluation')
    path=FOLDER/f'{suite}-{mode}'
    data=trial.BENCH['CHECK']['load'](path/'run.log')
    if set(data)!={('phase33',1)}:
        raise ValueError('Incomplete application trial')
    rows=data['phase33',1]
    prompts=ev.read(FOLDER/(suite+'.json'))
    if list(rows)!=[p['id'] for p in prompts]:
        raise ValueError('Changed case list')
    for p in prompts:
        replies=rows[p['id']]
        if len(replies)!=len(p['turns']) or any('could not verify this request' in r['answer'] for r in replies):
            raise ValueError('Incomplete replies '+p['id'])
    audit_calls(path,rows)
    calls=ev.lines(path/'calls.jsonl')
    tasks={stage(r['schema']):(r['prompt'],r['schema']) for r in ev.read(REPORT/'training.json')}
    verify_calls(calls,mode,responses(suite,mode),tasks)
    weights='stock' if mode=='stock' else checkpoint(PATHS[mode])
    if weights!=plan['checkpoints'].get(mode,'stock'):
        raise ValueError('Weights changed')
    return dict(weights=weights,log=lab.sha(path/'run.log'),calls=lab.sha(path/'calls.jsonl'),
                counts=Counter(c['source'] for c in calls),
                stages=Counter(c['stage'] for c in calls),
                live=Counter(c['stage'] for c in calls if c['source']=='adapted')),rows


def verified(suite,mode):
    receipt,rows=audit(suite,mode)
    if receipt!=ev.read(FOLDER/f'{suite}-{mode}'/'verified.json'):
        raise ValueError('Changed trace')
    return receipt,rows


def run():
    plan=lock()
    for suite,mode in RUNS:
        check()
        path=FOLDER/f'{suite}-{mode}'
        if mode!='stock' and checkpoint(PATHS[mode])!=plan['checkpoints'][mode]:
            raise ValueError('Adapter changed')
        if not (path/'verified.json').exists():
            if not path.exists():
                trial.prior.run_application(suite,mode,FOLDER,DRIVER)
            save(path/'verified.json',audit(suite,mode)[0])
        receipt,rows=verified(suite,mode)
        print(suite,mode,len(rows),receipt['live'],flush=True)
        if mode==list(NEW)[-1] and suite=='fresh':
            from parcel5_context_score import fresh
            save(REPORT/'fresh.json',fresh())


if __name__=='__main__':
    run()
