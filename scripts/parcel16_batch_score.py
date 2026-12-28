"""Re-score paired 16-layer comparisons, with diagnostics on actual planner decisions."""
from collections import Counter, defaultdict
from statistics import median
import sys

from parcel16_batch_eval import ARMS, DATA, FOLDER, PATHS, PRIMARY, grid, verify_run
from parcel16_data import Access, THROUGH, catalog, offer
from parcel16_eval import BENCH, check_lock, ev, inputs, key_digest, lab, prior, sft
from parcel16_model import PRIMARY as EXPANDED, replay
from parcel16_probe_eval import check as probe_keys
from parcel16_score import matched
from parcel16_stats import paired as family_test
from parcel_sft_score import families, paired, properties, summarize

BASE = lab.ROOT/'.local-planning/pre5/regression/run.log'


def verified(suite,mode):
    folder = FOLDER/f'{suite}-{mode}'
    record = ev.read(folder/'verified.json')
    if record!=verify_run(suite,mode):
        raise ValueError('Trace has changed')
    if suite=='browser':
        return prior.browser_score(folder)
    return prior.read_run(folder,replay_modes=(mode,) if replay(suite,mode) else ())[0]


def coverage(reply):
    return next((r for r in reply['proposals'] if 'coverage' in r),{})


def first_changes(before, after, losses):
    """Locate the first changed proposal in every lost trajectory, before downstream effects."""
    changed = {}
    for key in losses:
        for turn,(old,new) in enumerate(zip(before[key],after[key],strict=True),1):
            if old['proposals']==new['proposals']:
                continue
            x,y = coverage(old),coverage(new)
            if x and y and x['coverage']!=y['coverage']:
                field = x['coverage']+' to '+y['coverage']
            elif x and y and x['status']!=y['status']:
                field = 'status'
            elif x and y and x['rank']!=y['rank']:
                field = 'rank'
            else:
                field = 'other'
            changed[key]=dict(turn=turn, before=x, after=y, field=field)
            break
        if key not in changed:
            changed[key]=dict(field='no changed proposal')
    return dict(summary=Counter(v['field'] for v in changed.values()),changes=changed)


def detail(cases,rows):
    turns, decisions = defaultdict(Counter),defaultdict(Counter)
    steps = {}
    for c in cases:
        key = c['id']
        steps[key]=[]
        for i,r in enumerate(rows[key]):
            if 'control' in c:
                kind=c['control']
                outcome=BENCH['classify'](c,[r],[])
            else:
                check=c['checks'][i]
                kind=('numeric' if check['expected'] is not None else
                       'clarification' if check.get('missing') else 'unsupported')
                outcome=BENCH['trajectory'](dict(checks=[check]),[r])
            steps[key].append(outcome)
            turns[kind][outcome]+=1
            turns['continuation' if i else 'opening'][outcome]+=1
            decisions[kind][coverage(r).get('coverage','not reached')]+=1
    return dict(steps=steps,turns=turns,decisions=decisions)


def indexed(folder):
    index={}
    for row in ev.lines(folder/'calls.jsonl'):
        if row['coverage'] and index.setdefault(row['digest'],row['decision'])!=row['decision']:
            raise ValueError('Conflicting decisions for the same input')
    return index


def availability(cases,baseline,rows):
    """Count lost coverage on answerable requests up to the first divergent proposal."""
    names = catalog()
    by_binding=defaultdict(Counter)
    for c in cases:
        key=c['id']
        if 'control' in c:
            continue
        for i,(q,reply,other) in enumerate(zip(c['turns'],baseline[key],rows[key],strict=True)):
            step=c['checks'][i]
            if ((step['expected'] is not None or step.get('missing')) and
                    coverage(reply).get('coverage')=='available' and coverage(other)):
                bindings=offer(q,names,Access(),THROUGH).bindings
                bound=any(n in sum(names.values(),[]) for n in bindings)
                label=('follow-up' if i else 'opening')+(' named' if bound else ' unnamed')
                by_binding[label][coverage(other)['coverage']]+=1
            if reply['proposals']!=other['proposals']:
                break
    return by_binding


def diagnostic(suite,cases):
    modes=['stock',*ARMS]
    if suite=='fresh':
        modes.insert(1,EXPANDED)
    reports,indices={},{}
    for mode in modes:
        folder=FOLDER/f'{suite}-{mode}'
        rows=verified(suite,mode)
        if mode=='stock':
            baseline=rows
            ref={c['id']:BENCH['classify'](c,rows[c['id']],[]) for c in cases}
        report=summarize(cases,rows,ref)
        report.update(detail(cases,rows))
        report['run']=ev.read(folder/'verified.json')
        if not report['run']['counts'].get('recorded'):
            report['median_ms']=median(r['ms'] for replies in rows.values() for r in replies)
        if suite=='fresh':
            report.update(families(cases,report))
            report['properties']=properties(cases,rows)
        report['availability']=availability(cases,baseline,rows)
        report['first_changes']=first_changes(baseline,rows,report['losses'])
        report['multi']=Counter(report['outcomes'][c['id']] for c in cases if len(c['turns'])>1)
        if mode!='stock':
            report['paired']=family_test(cases,ref,report['outcomes'])
            if mode in (PRIMARY,EXPANDED) and suite=='fresh':
                report['paired']['bonferroni_p']=min(1.,2*report['paired']['sign_flip_p'])
        if mode in ARMS or suite=='probe':
            report['responses']=rows
        reports[mode]=report
        indices[mode]=indexed(folder)
        print(suite,mode,report['current'],report['first_changes']['summary'],flush=True)
    return dict(cases=cases,runs=reports,matched=matched(indices,modes),balanced=matched(indices,list(ARMS)))


def main(probe=False):
    PATHS.update(ARMS)
    if grid()!=ev.read(DATA/'batch-grid.json'):
        raise ValueError('Changed adapter training records')
    if probe:
        return diagnostic('probe',probe_keys())
    lock=check_lock()
    cases,refs=inputs()
    if ({name:key_digest(b) for name,b in cases.items()}!=lock['keys'] or
            key_digest(refs)!=lock['reference']):
        raise ValueError('Changed prompt or scoring data')
    archived=BENCH['CHECK']['load'](BASE)['phase33',1]
    reference=summarize(cases['regression'],archived,refs['regression'])
    if reference['outcomes']!=refs['regression']:
        raise ValueError('Unverified corrected trace')
    data=dict(baseline_log=lab.sha(BASE),fresh=diagnostic('fresh',cases['fresh']))
    for mode in (EXPANDED, PRIMARY):
        rows=verified('regression',mode)
        result=summarize(cases['regression'],rows,refs['regression'])
        result['first_changes']=first_changes(archived,rows,result['losses'])
        result['run']=ev.read(FOLDER/('regression-'+mode)/'verified.json')
        result['changed']={k:rows[k] for k,v in refs['regression'].items() if result['outcomes'][k]!=v}
        data.setdefault('regression',{})[mode]=result
        print(mode,result['current'],result['first_changes']['summary'],flush=True)
    before=refs['application']
    answers=verified('application',PRIMARY)
    app=summarize(cases['application'],answers,before)
    for group in ('live_new','live_professor'):
        keys=ev.read(prior.ARCHIVE)[group]
        app[group]=paired({k:before[k] for k in keys},{k:app['outcomes'][k] for k in keys})
    data['application']=dict(app,responses=answers)
    data['browser']=dict(corrected=ev.read(prior.ARCHIVE)['browser']['current'],
                         primary=verified('browser',PRIMARY))
    return data


if __name__=='__main__':
    probe='probe' in sys.argv
    sft.dump(DATA/('probe-results.json' if probe else 'batch-comparison.json'),main(probe))
