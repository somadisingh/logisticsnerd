"""Admit components once, then test only exposed existing trajectories."""
from collections import Counter
from itertools import product
from statistics import median
from time import time_ns
import sys

from pre7_common import (REPORT,WORK,FOLDER,HERE,TASKS,PANELS,SEEDS,RATES,EPOCHS,
                         prior,checked,check_sources,sources,digest,ev,lab,seal)
from pre7_features import safe,sample,safeguards
from pre7_model import MODE,replay,identify
from parcel_sft_eval import BENCH,run_application
from parcel_sft_score import audit_calls
from parcel6_score import report

ACTIVE_PANELS = PANELS[:3]


def exposed(replies):
    """Task exposure from the old submitted decisions alone, never the grade or answer."""
    result = set()
    for r in replies:
        steps = r['proposals']
        if any(set(p)=={'relation'} and p['relation'] in ('independent','continuation','ambiguous')
               and i>0 and 'focus' in steps[i-1] for i,p in enumerate(steps)):
            result.add('relation')
        # Only standalone plans see planningPrompt. Amendments see patchPrompt.
        if any('output' in p for p in steps) and any('measure' in p for p in steps):
            result.add('plan')
        if any('coverage' in a and b and set(b.values())<= {'lookback','transit'}
               for a,b in zip(steps,steps[1:])):
            result.add('duration')
        # A removal has its own augmented system prompt, deliberately unchanged.
        removal = any(any(k.startswith('prior_') and v=='discard' for k,v in p.items()) for p in steps)
        if not removal and any(set(p)=={'missing','verdict'} for p in steps):
            result.add('verify')
    return result


def archive(suite):
    if suite not in ACTIVE_PANELS:
        raise ValueError('Outside pre7 scope')
    path = prior.REPORT/f'{suite}.json'
    result = ev.read(prior.REPORT/'results.json')
    if lab.sha(path)!=result['reports'][path.name]:
        raise ValueError('Changed supervised comparison')
    data = ev.read(path)
    root = prior.FOLDER/f'{suite}-supervised'
    receipt = data['runs']['supervised']['receipt']
    if (data['lock']!=result['lock'] or receipt!=ev.read(root/'verified.json') or
        receipt['calls']!=lab.sha(root/'calls.jsonl') or receipt['log']!=lab.sha(root/'run.log')):
        raise ValueError('Changed baseline receipt')
    rows = BENCH['CHECK']['load'](root/'run.log')['phase33',1]
    if data['runs']['supervised']['responses']!=rows:
        raise ValueError('Changed archived predictions')
    audit_calls(root,rows)
    return data,rows,root


def subset(suite,admitted):
    data,rows,root = archive(suite)
    membership = {key:sorted(set(admitted)&exposed(replies)) for key,replies in rows.items()}
    scope = {k:v for k,v in membership.items() if v}
    cases = [c for c in data['cases'] if c['id'] in scope]
    return cases,scope,root


def submissions():
    training = checked()
    weights = dict(training['weights'])
    accepted,documents = [],[]
    for task in TASKS:
        features,fit,decoder = [REPORT/f'{task}-{p}.json' for p in ('features','fit','decoder')]
        docs = [features,fit,decoder]
        documents.extend(docs)
        cache,choice,greedy = map(ev.read,docs)
        trace = WORK/f'{task}-trace.json'
        model = WORK/f'{task}-model.npz'
        if (cache['lock']!=lab.sha(REPORT/'training-lock.json') or choice['lock']!=cache['lock']
              or lab.sha(WORK/f'{task}-features.npz')!=cache['sha'] or choice['features']!=lab.sha(features)
              or greedy['fit']!=lab.sha(fit) or choice['model']!=lab.sha(model)
              or choice['trace']!=lab.sha(trace) or not greedy['zero_parity']):
            raise ValueError('Unverified training record '+task)
        runs = ev.read(trace)
        if [(r['rate'],r['seed']) for r in runs]!=list(product(RATES,SEEDS)):
            raise ValueError('Incomplete training grid')
        for r in runs:
            if len(r['epochs'])!=max(EPOCHS) or not r['steps']:
                raise ValueError('Incomplete trace')
            for e in EPOCHS:
                epoch = r['epochs'][e-1]
                if lab.sha(WORK/'epochs'/epoch['path'])!=epoch['sha']:
                    raise ValueError('Checkpoint changed')
        a,b = choice['base'],choice['trained']
        eligible = (b['score']>a['score']+1e-12 and choice['grid'][0]['improved']>=2 and
                    safe(task,a['guard'],b['guard']))
        rows = ev.read(WORK/f'{task}.json')
        idx = sample(rows)
        if (eligible!=choice['eligible'] or greedy['ids']!=[rows[i]['id'] for i in idx]
                or greedy['targets']!=[rows[i]['target'] for i in idx]):
            raise ValueError('Invalid admission or development set')
        for label in ('base','trained'):
            result = greedy[label]
            if (result['guard']!=safeguards(task,greedy['targets'],result['predictions'])
                    or result['correct']!=sum(x==y for x,y in zip(greedy['targets'],result['predictions'],strict=True))):
                raise ValueError('Invalid decoder metadata')
        a,b = greedy['base'],greedy['trained']
        eligible = eligible and b['correct']>=a['correct'] and safe(task,a['guard'],b['guard'],True)
        if eligible!=greedy['eligible']:
            raise ValueError('Decoder admission mismatch')
        if eligible:
            accepted.append(task)
            weights[task] = lab.sha(model)
    return accepted,weights,documents,training['data']['prompts']


def freeze():
    accepted,weights,files,prompts = submissions()
    files += [REPORT/'training-lock.json',prior.REPORT/'postgres.json',BENCH['CONTROL']]
    files += [HERE/name for name in ('pre7_model.py','pre7_eval.py','pre7_score.py','parcel_sft_eval.py',
        'parcel_sft_score.py','parcel6_score.py','parcel16_batch_score.py','parcel16_stats.py',
        'benchmark-parcel-phase33.py','check-semantics.py','evaluate-semantics.mjs','p6r_model.py',
        'parcel5_split_model.py','parcel5_context_model.py','parcel_sft_model.py','guide_services.py')]
    old = ev.read(prior.REPORT/'evaluation-lock.json')
    if lab.sha(prior.REPORT/'postgres.json')!=old['sources'][str((prior.REPORT/'postgres.json').relative_to(lab.ROOT))]:
        raise ValueError('Changed numerical reference')
    panels = {}
    print('Admitted pre7',accepted,flush=True)
    for suite in ACTIVE_PANELS if accepted else ():
        cases,scope,root = subset(suite,accepted)
        if not cases:
            continue
        blind = BENCH['questions'](cases)
        if any(set(c)!={'id','turns'} for c in blind):
            raise ValueError('Unblinded application inputs')
        panels[suite] = dict(cases=len(cases),turns=sum(len(c['turns']) for c in cases),exposure=scope)
        cached = []
        for c in ev.lines(root/'calls.jsonl'):
            if not c['structured']:
                continue
            if c['weights']!=old['models']['supervised'] and c['weights']!=old['coverage'] and c['weights']!='stock':
                raise ValueError('Unknown archive weights')
            cached.append({k:c[k] for k in ('digest','decision','weights')})
        for suffix,payload in [('.json',blind),('-keys.json',cases),('-replay.json',cached)]:
            path = FOLDER/f'{suite}{suffix}'
            seal(path,payload)
            files.append(path)
        files.append(prior.REPORT/f'{suite}.json')
        print('Relevant',suite,len(cases),'conversations',panels[suite]['turns'],'turns',flush=True)
    if accepted and not panels:
        raise ValueError('No admitted task exposure')
    plan = dict(admitted=accepted,weights=weights,panels=panels,prompts=prompts,output_task=old['output_task'],
                sources=sources(files))
    seal(REPORT/'evaluation-lock.json',plan)
    return plan


def check():
    lock = ev.read(REPORT/'evaluation-lock.json')
    check_sources(lock)
    accepted,weights,_,prompts = submissions()
    if accepted!=lock['admitted'] or weights!=lock['weights'] or prompts!=lock['prompts']:
        raise ValueError('Changed submissions')
    return lock


def audit_trace(calls,suite,lock,cache):
    times = {t:[] for t in lock['admitted']}
    for c in calls:
        task = c['stage']
        weights = lock['weights'].get(task,'stock')
        if (c['coverage']!=(task=='coverage') or weights!=c['weights'] or
                c['structured']!=('decision' in c) or task not in (*TASKS,'coverage','output','stock','reference_review')):
            raise ValueError('Invalid inference metadata')
        if task in TASKS or c['prompt_hash'] in lock['prompts'].values():
            if not c['structured'] or identify(c['prompt_hash'],c['schema'],lock['prompts'])!=task:
                raise ValueError('Misrouted stage')
        if task in times:
            if c['source']!='adapted' or c['ns']<=0:
                raise ValueError('Expected a live adapted decision')
            times[task].append(c['ns']/1e6)
        if c['source']=='recorded':
            if c['ns']!=0 or not c['structured'] or cache.get((c['digest'],weights))!=c['decision']:
                raise ValueError('Unverified replay')
        elif c['ns']<=0 or c['source']!=('stock' if weights=='stock' else 'adapted'):
            raise ValueError('Incorrect model provenance')
    if not any(times.values()):
        raise ValueError('No admitted task called')
    return dict(stages=Counter(c['stage'] for c in calls),sources=Counter(c['source'] for c in calls),
                live_ms={t:median(v) for t,v in times.items() if v},
                adapted_calls={t:len(v) for t,v in times.items()},live_model_seconds=sum(c['ns'] for c in calls)/1e9)


def audit(suite,lock):
    folder = FOLDER/f'{suite}-{MODE}'
    data = BENCH['CHECK']['load'](folder/'run.log')
    if set(data)!={('phase33',1)}:
        raise ValueError('Invalid trial')
    rows = data['phase33',1]
    prompts = ev.read(FOLDER/f'{suite}.json')
    if list(rows)!=[c['id'] for c in prompts]:
        raise ValueError('Incomplete conversations')
    for p in prompts:
        replies = rows[p['id']]
        if len(replies)!=len(p['turns']) or any(r['status']!=200 or not r['answer'] or
                'could not verify this request' in r['answer'] for r in replies):
            raise ValueError('Failed generation '+p['id'])
    audit_calls(folder,rows)
    calls = ev.lines(folder/'calls.jsonl')
    stats = audit_trace(calls,suite,lock,replay(suite,lock))
    # Each included conversation must actually reach an admitted model decision.
    offset = 0
    trace = [c for c in calls if c['structured']]
    for key,replies in rows.items():
        stop = offset+sum(len(t['proposals']) for t in replies)
        if not any(t['stage'] in lock['admitted'] for t in trace[offset:stop]):
            raise ValueError('Unexpected task exposure for '+key)
        offset = stop
    return dict(stats,calls=lab.sha(folder/'calls.jsonl'),log=lab.sha(folder/'run.log'),
                lock=lab.sha(REPORT/'evaluation-lock.json'),suite=suite),rows


def verified(suite,lock):
    receipt,rows = audit(suite,lock)
    if receipt!=ev.read(FOLDER/f'{suite}-{MODE}/verified.json'):
        raise ValueError('Changed receipt')
    return receipt,rows


def run():
    from pre7_score import score_suite,finish
    if not (REPORT/'evaluation-lock.json').exists():
        freeze()
    lock = check()
    results = {}
    for suite,info in lock['panels'].items():
        folder = FOLDER/f'{suite}-{MODE}'
        if not (folder/'verified.json').exists():
            if folder.exists():
                log = folder/'run.log'
                complete = log.exists() and sum(line.startswith('{"id"') for line in log.read_text().splitlines())>=info['cases']
                if not complete:
                    folder.rename(WORK/f'incomplete-{folder.name}-{time_ns()}')
            if not folder.exists():
                run_application(suite,MODE,FOLDER,'scripts/pre7_model.py')
            receipt,_ = audit(suite,lock)
            seal(folder/'verified.json',receipt)
        results[suite] = score_suite(suite,lock)
    check_sources(lock)
    finish(results,lock)


if __name__=='__main__':
    run()
