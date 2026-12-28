"""Verify the locked Phase 5 seed 109 comparison, then evaluate and score locally."""
from collections import Counter
from pathlib import Path
import json
import sys

import parcel5_context_eval as previous
from parcel5_context_score import first_change
from parcel16_batch_score import BASE, detail
from parcel16_stats import paired as family_test
from parcel_sft_score import audit_calls, paired, summarize
from parcel5_split_train import (REPORT, PRIOR, WORK, HERE, FOLDER, verify, trial, save,
                                 digest, checkpoint, ev, lab)
from parcel5_split_model import RUNS, MODES, confirm, paths_for, responses, route, stage

DRIVER='scripts/parcel5_split_model.py'


def check_inputs():
    train=verify()
    previous.check()
    hold=ev.read(REPORT/'holdout-lock.json')
    if (hold['baseline']!=train['baseline'] or any(lab.sha(lab.ROOT/n)!=h for n,h in hold['sources'].items())
        or digest(ev.read(FOLDER/'unseen-keys.json'))!=hold['keys']):
        raise ValueError('Changed holdout')
    return train,hold


def lock():
    train,hold=check_inputs()
    prior=ev.read(PRIOR/'regression.json')
    if prior['plan']['reference_log']!=lab.sha(BASE):
        raise ValueError('Changed historical reference')
    previous.verified('regression','joint109')
    files=[Path(__file__),lab.ROOT/DRIVER,REPORT/'training-lock.json',REPORT/'holdout-lock.json',
           PRIOR/'joint-regression.json',PRIOR/'regression.json',HERE/'parcel5_context_eval.py',
           HERE/'parcel5_context_model.py',HERE/'parcel5_context_score.py',HERE/'parcel_sft_score.py',
           HERE/'parcel_sft_eval.py',HERE/'parcel16_stats.py',HERE/'parcel16_batch_score.py',
           HERE/'check-semantics.py',HERE/'test-parcel-chat.mjs',HERE/'evaluate-semantics.mjs',
           HERE/'parcel5-split-run.sh',trial.prior.ARCHIVE]
    plan=dict(baseline=train['baseline'],coverage=train['coverage']['adapters.safetensors'],
              runs=RUNS,direct=hold['direct'],sources={str(p.relative_to(lab.ROOT)):lab.sha(p) for p in files})
    save(REPORT/'evaluation-lock.json',plan)
    print('Verified source files and evaluation plan',RUNS,flush=True)


def check():
    train,_=check_inputs()
    plan=ev.read(REPORT/'evaluation-lock.json')
    if (digest(plan['runs'])!=digest(RUNS) or plan['coverage']!=train['coverage']['adapters.safetensors']
        or any(lab.sha(lab.ROOT/n)!=h for n,h in plan['sources'].items())):
        raise ValueError('Evaluation inputs changed')


def direct_score():
    check()
    confirm()
    gold=ev.read(REPORT/'contrast.json')
    predicted=ev.read(WORK/'direct-predictions.json')
    blind=ev.read(FOLDER/'blind.json')
    for x,y,prompt in zip(gold,predicted,blind,strict=True):
        if (y['id']!=prompt['id'] or json.loads(prompt['user'])!={k:x[k] for k in ('previousRequest','question')}
            or y['focus'] not in prompt['schema']['properties']['focus']['enum']):
            raise ValueError('Changed blind decision or focus')
    result={'responses':predicted}
    for mode in ('stock','split'):
        labels={label:Counter(y[mode] for x,y in zip(gold,predicted,strict=True) if x['relation']==label)
                for label in sorted({x['relation'] for x in gold})}
        missed={x['family'] for x,y in zip(gold,predicted,strict=True) if x['relation']!=y[mode]}
        result[mode]=dict(passed=sum(counts[label] for label,counts in labels.items()),confusion=labels,
                          complete_families=len({x['family'] for x in gold}-missed))
        print('Direct',mode,result[mode],flush=True)
    save(REPORT/'direct.json',result)
    return result


def verify_trace(calls,mode,cache,weights,tasks):
    for c in calls:
        task=c['stage']
        adapter=route(mode,task)
        if (task!=stage(c.get('schema',{})) or c['coverage']!=(task=='coverage') or
            c['weights']!=weights.get(adapter,'stock') or c['source'] not in ('adapted','stock','recorded')
            or (c['source']=='adapted')!=(adapter!='stock')):
            raise ValueError('Wrong model for task')
        if task!='stock':
            prompt,schema=tasks[task]
            if (c['source']=='recorded' or c['prompt']!=prompt or
                not previous.task_schema(task,c['schema'],schema)):
                raise ValueError('Wrong prompt, grammar or replay at live stage')
        if {'coverage','relation'} & set(c.get('decision',{})) and 'schema' not in c:
            raise ValueError('Missing model schema')
        if 'schema' in c:
            fields=c['schema']['properties']
            decision=c.get('decision',{})
            if fields.keys()!=decision.keys() or any(decision[k] not in v['enum'] for k,v in fields.items()):
                raise ValueError('Decision outside model grammar')
        if c['source']=='recorded' and (c['digest'] not in cache or cache[c['digest']]!=c['decision']):
            raise ValueError('Unverified stock replay')
    if not any(c['coverage'] for c in calls):
        raise ValueError('Missing coverage calls')


def audit(suite,mode):
    check()
    confirm()
    folder=FOLDER/f'{suite}-{mode}'
    if suite=='browser':
        rows=trial.prior.browser_score(folder)
    else:
        data=trial.BENCH['CHECK']['load'](folder/'run.log')
        if set(data)!={('phase33',1)}:
            raise ValueError('Missing evaluation')
        rows=data['phase33',1]
        questions=ev.read(FOLDER/(suite+'.json'))
        if list(rows)!=[q['id'] for q in questions]:
            raise ValueError('Incomplete scenario list')
        for q in questions:
            replies=rows[q['id']]
            if len(replies)!=len(q['turns']) or any('could not verify this request' in r['answer'] for r in replies):
                raise ValueError('Incomplete inference '+q['id'])
        audit_calls(folder,rows)
    tasks={stage(r['schema']):(r['prompt'],r['schema']) for r in ev.read(PRIOR/'training.json')}
    weights={k:checkpoint(p) for k,p in paths_for(mode).items()}
    calls=ev.lines(folder/'calls.jsonl')
    verify_trace(calls,mode,responses(suite,mode),weights,tasks)
    receipt=dict(weights=weights,calls=lab.sha(folder/'calls.jsonl'),log=lab.sha(folder/'run.log'),
                 sources=Counter(c['source'] for c in calls),stages=Counter(c['stage'] for c in calls))
    return receipt,rows


def verified(suite,mode):
    receipt,rows=audit(suite,mode)
    if ev.read(FOLDER/f'{suite}-{mode}'/'verified.json')!=receipt:
        raise ValueError('Changed trace')
    return rows


def compare(reference,actual,old,now):
    diff=paired(reference,actual)
    diff['changes']={k:dict(before=reference[k],after=actual[k],first=first_change(old[k],now[k]))
                     for k in reference if reference[k]!=actual[k]}
    return diff


def check_isolation(suite,old_path,old_rows,new_rows):
    # Match every shared inventory input and check all divergent trajectories.
    def index(path):
        decisions={}
        for c in ev.lines(path/'calls.jsonl'):
            if c['coverage'] and decisions.setdefault(c['digest'],c['decision'])!=c['decision']:
                raise ValueError('Conflicting coverage for one input')
        return decisions
    a,b=index(old_path),index(FOLDER/(suite+'-split'))
    common=a.keys() & b.keys()
    if not common or any(a[k]!=b[k] for k in common):
        raise ValueError('Frozen coverage behavior changed')
    diffs={}
    for key in old_rows:
        change=first_change(old_rows[key],new_rows[key])
        if change['fields']!=['unchanged proposals']:
            diffs[key]=change
    return dict(identical_coverage_requests=len(common),first_changes=diffs,
                unexpected=[k for k,row in diffs.items() if row['fields']!=['relation']])


def fresh():
    cases=ev.read(FOLDER/'unseen-keys.json')
    rows={m:verified('fresh',m) for m in MODES}
    ref={c['id']:trial.BENCH['classify'](c,rows['stock'][c['id']],[]) for c in cases}
    reports={}
    for m,samples in rows.items():
        r=summarize(cases,samples,ref)
        r.update(detail(cases,samples))
        r['responses']=samples
        r['paired_vs_stock']=family_test(cases,ref,r['outcomes'])
        reports[m]=r
        print('fresh',m,r['current'],flush=True)
    left,right=reports['coverage']['outcomes'],reports['split']['outcomes']
    reports['vs_coverage']=compare(left,right,rows['coverage'],rows['split'])
    reports['paired_vs_coverage']=family_test(cases,left,right)
    reports['isolation']=check_isolation('fresh',FOLDER/'fresh-coverage',rows['coverage'],rows['split'])
    save(REPORT/'fresh.json',reports)
    return reports


def score():
    direct=direct_score()
    fresh_results=fresh()
    batches,refs=trial.inputs()
    original=trial.BENCH['CHECK']['load'](BASE)['phase33',1]
    if summarize(batches['regression'],original,refs['regression'])['outcomes']!=refs['regression']:
        raise ValueError('Historical baseline failed verification')
    results=dict(fresh=fresh_results,direct=direct)
    for suite in ('regression','application'):
        cases=batches[suite]
        if trial.BENCH['questions'](cases)!=ev.read(FOLDER/(suite+'.json')):
            raise ValueError('Historical prompt mismatch')
        rows=verified(suite,'split')
        r=summarize(cases,rows,refs[suite])
        if suite=='regression':
            coverage=trial.verified(suite,'both109')
            _,joint=previous.verified(suite,'joint109')
            for key,old in [('coverage',coverage),('joint',joint)]:
                before=summarize(cases,old,refs[suite])['outcomes']
                r['vs_'+key]=compare(before,r['outcomes'],old,rows)
            r['isolation']=check_isolation(suite,trial.FOLDER/'regression-both109',coverage,rows)
            r['changed']={k:rows[k] for k,v in r['outcomes'].items() if v!=refs[suite][k]
                          or k in r['vs_coverage']['changes']}
        else:
            r['responses']=rows
            for part in ('live_new','live_professor'):
                keys=ev.read(trial.prior.ARCHIVE)[part]
                r[part]=paired({k:refs[suite][k] for k in keys},{k:r['outcomes'][k] for k in keys})
        results[suite]=r
        print(suite,r['current'],'gained/lost/new incorrect',len(r['gains']),len(r['losses']),len(r['new_incorrect']),flush=True)
    results['browser']=verified('browser','split')
    results['baseline_browser']=ev.read(trial.prior.ARCHIVE)['browser']['current']
    results['checkpoint']=confirm()['relation']
    results['coverage']=confirm()['coverage']
    save(REPORT/'results.json',results)
    print('Results verified and saved.',flush=True)


def run():
    check()
    confirm()
    for suite,mode in RUNS:
        folder=FOLDER/f'{suite}-{mode}'
        if not folder.exists():
            trial.prior.run_application(suite,mode,FOLDER,DRIVER)
        receipt,_=audit(suite,mode)
        save(folder/'verified.json',receipt)
        print('Verified',suite,mode,receipt['stages'],flush=True)
        if suite=='fresh' and mode=='split':
            fresh()
    score()


if __name__=='__main__':
    {'lock':lock,'check':check,'direct':direct_score,'run':run,'score':score}[sys.argv[1]]()
