"""Freeze all submissions, run the unchanged app in isolation and audit model decisions."""
from collections import Counter
from statistics import median
import sys
from time import time_ns

import parcel6_eval as old
from parcel6_inputs import archived, BENCH, verify_keys
from parcel_sft_eval import run_application, browser_score
from parcel_sft_score import audit_calls, summarize
from p6r_common import (FOLDER, HERE, WORK, REPORT, CANDIDATES, SEEDS, METHODS, RATES, PASSES,
                        checked, baseline, checkpoint, lab, digest, ev, seal, sources, check_sources)
from p6r_model import RUNS, HISTORY, SUITES, cache_for, identify


def historical(name):
    if name=='prior':
        receipt, rows = old.verified('fresh','previous',old.check())
        return receipt, rows, old.FOLDER/'fresh-previous'
    rows, folder = archived(name)
    return ev.read(folder/'verified.json'), rows, folder


def export(suite, cases):
    blind = BENCH['questions'](cases)
    if (len({c['id'] for c in cases})!=len(cases)
            or any(set(x)-{'id','turns','control'} for x in blind)):
        raise ValueError('Unblinded or duplicate prompts')
    seal(FOLDER/f'{suite}.json', blind)
    seal(FOLDER/f'{suite}-keys.json', cases)
    return dict(cases=len(cases), turns=sum(len(c['turns']) for c in cases), keys=digest(cases))


def history(coverage):
    _, refs = baseline.verify()
    original = old.inputs()
    info = {}
    for suite in HISTORY:
        source = 'fresh' if suite=='prior' else suite
        cases = ev.read(old.FOLDER/f'{source}-keys.json')
        receipt, rows, folder = historical(suite)
        prior = ev.read(old.REPORT/f'{source}.json')['runs']['previous']
        ref = refs.get(suite,prior['outcomes'])
        if (digest(cases)!=original[source]['keys'] or prior['outcomes']!=ref
                or prior['responses']!=rows or summarize(cases,rows,ref)['outcomes']!=ref):
            raise ValueError('Archived score mismatch')
        replay = []
        for c in ev.lines(folder/'calls.jsonl'):
            if 'decision' not in c or 'output' in c['decision']:
                continue
            weights = coverage if c['coverage'] else 'stock'
            if (c['coverage']!=('coverage' in c['decision']) or c.get('weights',weights)!=weights
                    or (c['source']=='adapted')!=c['coverage']):
                raise ValueError('Unexpected 109 archive')
            replay.append(dict(digest=c['digest'], weights=weights, decision=c['decision']))
        seal(FOLDER/f'{suite}-replay.json', replay)
        info[suite] = dict(export(suite,cases), log=receipt['log'], calls=receipt['calls'],
                           replay=len(replay), passed=Counter(ref.values())['passed'])
        print('Reproduced', suite, info[suite]['passed'], '/', len(cases))
    return info


def submissions():
    rows, messages = checked()
    decision = ev.read(REPORT/'selection.json')
    decoder = ev.read(REPORT/'decoder.json')
    if (decision['lock']!=lab.sha(REPORT/'training-lock.json')
            or decision['trace']!=lab.sha(WORK/'trace.json') or decision['features']!=lab.sha(WORK/'features.npz')
            or decoder['selection']!=lab.sha(REPORT/'selection.json')
            or decoder['zero']!=decoder['previous'] or len(decoder['ids'])!=27):
        raise ValueError('Unverified selection or decoder')
    runs = ev.read(WORK/'trace.json')['runs']
    from itertools import product
    if [(r['method'],r['rate'],r['seed']) for r in runs]!=list(product(METHODS,RATES,SEEDS)):
        raise ValueError('Incomplete training')
    orders = {}
    for r in runs:
        batches = [s['batch'] for s in r['steps']]
        if (len(batches)!=240 or orders.setdefault(r['seed'],batches)!=batches
                or [s['epoch'] for s in r['epochs'] if 'sha' in s]!=list(PASSES)
                or any(sorted(i for b in batches[j:j+20] for i in b)!=list(range(540))
                       for j in range(0,len(batches),20))):
            raise ValueError('Unmatched training schedule')
        for s in r['epochs']:
            if 'sha' in s and lab.sha(WORK/'epochs'/s['path'])!=s['sha']:
                raise ValueError('Changed checkpoint')
    models = {arm:lab.sha(WORK/f'{arm}.npz') for arm in CANDIDATES}
    for arm,value in models.items():
        if decision[arm]['sha']!=value or decision[arm]['method'] not in (
                ('supervised',) if arm=='supervised' else METHODS[1:]):
            raise ValueError('Unexpected submission')
    return models, rows, digest([messages['prompt'],messages['schema']])


def freeze():
    from p6r_panel import panel

    models, rows, output_task = submissions()
    coverage = checkpoint(baseline.adapter_paths()['coverage'])
    cases, overlap = panel([r['question'] for r in rows])
    families = Counter(c['family'] for c in cases)
    if len(cases)<96 or len(families)<24 or set(families)&{r['family'] for r in rows}:
        raise ValueError('Insufficient holdout')
    keys = verify_keys(cases, BENCH)
    if keys['deliveries']!=6718 or keys['date']!=BENCH['ANCHOR'].isoformat():
        raise ValueError('Incorrect replay')
    seal(REPORT/'postgres.json', keys)
    panels = dict(fresh=dict(export('fresh', cases), overlap=overlap, families=families,
                             numeric=keys['checked']))
    print('Checked unseen conversations',len(cases),'numeric keys',keys['checked'])
    panels.update(history(coverage))
    files = [REPORT/f for f in ('panel.md','training-lock.json','selection.json','features.json',
                                 'decoder.json','postgres.json','protocol.md')]
    files += [HERE/n for n in ('p6r_panel.py','p6r_model.py','p6r_eval.py','p6r_score.py',
        'parcel6_eval.py','parcel6_inputs.py','parcel6_score.py','parcel5_daily_keys.py',
        'parcel5_split_model.py','parcel5_context_model.py','parcel5_context_score.py',
        'parcel5_context_conversations.py','parcel_sft_eval.py','parcel_sft_score.py','parcel_sft_model.py',
        'parcel16_batch_score.py','parcel16_stats.py','check-parcel-phase31-keys.py',
        'benchmark-parcel-phase33.py','evaluate-semantics.mjs','check-semantics.py','test-parcel-chat.mjs',
        'guide_mlx.py','guide_services.py','ministral_phase6.py','parcel-sft.sh')]
    files += [old.REPORT/n for n in ('results.json','fresh.json','everyday.json','regression.json',
                                     'evaluation-lock.json')]
    files += [BENCH['CONTROL'], lab.ROOT/baseline.MANIFEST]
    files += [FOLDER/f'{suite}{suffix}' for suite in SUITES for suffix in ('.json','-keys.json')]
    files += [FOLDER/f'{suite}-replay.json' for suite in HISTORY]
    lock = dict(coverage=coverage, models=models, output_task=output_task, runs=RUNS, panels=panels,
                sources=sources(files))
    seal(REPORT/'evaluation-lock.json',lock)
    check()
    print('Locked all evaluations', models)


def check():
    lock = ev.read(REPORT/'evaluation-lock.json')
    check_sources(lock)
    models, _, signature = submissions()
    if (digest(RUNS)!=digest(lock['runs']) or models!=lock['models'] or signature!=lock['output_task']
            or lock['coverage']!=ev.read(REPORT/'training-lock.json')['weights']):
        raise ValueError('Submissions or task changed')
    return lock


def verify_calls(calls, mode, lock, cache):
    for c in calls:
        task = c['stage']
        weights = identify(task,mode,lock)
        if (task not in ('stock','coverage','output','reference_review') or c['weights']!=weights
                or (task=='coverage')!=c['coverage'] or c['structured']!=('decision' in c)):
            raise ValueError('Adapter isolation or completion failed')
        if c['structured'] and (('output' in c['decision'])!=(task=='output')
                               or ('coverage' in c['decision'])!=c['coverage']):
            raise ValueError('Wrong decision task')
        if task=='output' and (c.get('task_hash')!=lock['output_task'] or not c['structured']):
            raise ValueError('Output grammar changed')
        if c['source']=='recorded':
            if (task=='output' or not c['structured'] or c['ns']!=0
                    or cache.get((c['digest'],weights))!=c['decision']):
                raise ValueError('Invalid replay')
        elif c['ns']<=0 or c['source']!=('stock' if weights=='stock' else 'adapted'):
            raise ValueError('Invalid live generation')
    times = [c['ns']/1e6 for c in calls if c['stage']=='output']
    if not times or min(times)<=0:
        raise ValueError('No live output decisions')
    return dict(stages=Counter(c['stage'] for c in calls),sources=Counter(c['source'] for c in calls),
                live_model_seconds=sum(c['ns'] for c in calls)/1e9,output_median_ms=median(times))


def audit(suite, mode, lock):
    folder = FOLDER/f'{suite}-{mode}'
    if suite=='browser':
        rows = browser_score(folder)
    else:
        data = BENCH['CHECK']['load'](folder/'run.log')
        if set(data)!={('phase33',1)}:
            raise ValueError('Unexpected trial')
        rows = data['phase33',1]
        prompts = ev.read(FOLDER/f'{suite}.json')
        if list(rows)!=[r['id'] for r in prompts]:
            raise ValueError('Missing or reordered cases')
        for q in prompts:
            replies = rows[q['id']]
            if len(replies)!=len(q['turns']) or any('could not verify this request' in r['answer']
                    or ('control' not in q and (r['status']!=200 or not r['answer'])) for r in replies):
                raise ValueError('Incomplete inference '+q['id'])
        audit_calls(folder,rows)
    calls = ev.lines(folder/'calls.jsonl')
    stats = verify_calls(calls,mode,lock,cache_for(suite,mode,lock))
    if suite!='browser':
        stats['turn_median_ms'] = median(r['ms'] for steps in rows.values() for r in steps)
    return dict(stats, calls=lab.sha(folder/'calls.jsonl'),log=lab.sha(folder/'run.log'),
                lock=lab.sha(REPORT/'evaluation-lock.json'), mode=mode, suite=suite), rows


def verified(suite, mode, lock):
    receipt, rows = audit(suite,mode,lock)
    if receipt!=ev.read(FOLDER/f'{suite}-{mode}'/'verified.json'):
        raise ValueError('Receipt mismatch')
    return receipt, rows


def run():
    lock = check()
    for suite, mode in RUNS:
        folder = FOLDER/f'{suite}-{mode}'
        if (folder/'verified.json').exists():
            verified(suite, mode, lock)
            continue
        if folder.exists():
            # Preserve incomplete attempts after an interruption. Never retry a finished trial.
            log = folder/'run.log'
            if suite=='browser':
                complete = log.exists() and any(s.startswith('{"checked"') for s in log.read_text().splitlines())
            else:
                complete = log.exists() and sum(s.startswith('{"id"') for s in log.read_text().splitlines())>=lock['panels'][suite]['cases']
            if not complete:
                folder.rename(WORK/f'incomplete-{folder.name}-{time_ns()}')
        if not folder.exists():
            run_application(suite,mode,FOLDER,'scripts/p6r_model.py')
        receipt,_ = audit(suite, mode, lock)
        seal(folder/'verified.json',receipt)
        print('Verified', suite,mode, receipt['stages'], receipt['sources'],flush=True)
        if suite!='browser' and mode==CANDIDATES[-1]:
            from p6r_score import score_suite
            score_suite(suite,lock)
    from p6r_score import score
    score(check())


if __name__=='__main__':
    {'freeze':freeze, 'run':run, 'check':check}[sys.argv[1]]()
