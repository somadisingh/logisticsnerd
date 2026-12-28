"""Paired application evaluation and factorial estimates. No model or serving code runs here."""
from collections import Counter, defaultdict
from statistics import mean, median
import sys

from parcel16_batch_score import BASE, detail, first_changes, indexed
from parcel16_score import matched
from parcel16_stats import paired as family_test
from parcel_sft_score import paired, summarize
from parcel_dialogue_eval import (ARMS, BENCH, DATA, FOLDER, MODES, PRIMARY, SEEDS, check,
                                  digest, ev, grid, inputs, lab, prior, sft, verified)


def contrast(values):
    """Paired differences in pass counts. Never count seeds as independent scenarios."""
    diffs={}
    for seed in SEEDS:
        a,b,c,d=[values[f'{name}{seed}'] for name in ARMS]
        diffs[str(seed)]=dict(
            optimizer_original=b-a,optimizer_dialogue=d-c,
            data_default=c-a,data_corrected=d-b,
            optimizer=((b-a)+(d-c))/2,data=((c-a)+(d-b))/2,
            interaction=(d-c)-(b-a))
    return dict(seeds=diffs,average={k:mean(row[k] for row in diffs.values()) for k in diffs[str(SEEDS[0])]})


def coverage_groups(folder):
    groups=defaultdict(Counter)
    for c in ev.lines(folder/'calls.jsonl'):
        if not c['coverage']:
            continue
        data=c['input']
        for field in ('entities','same_bound'):
            groups[field+(' present' if data[field] else ' empty')][c['decision']['coverage']]+=1
    return groups


def fresh(cases):
    reports,indices={},{}
    for mode in MODES:
        folder=FOLDER/('fresh-'+mode)
        rows=verified('fresh',mode)
        if mode=='stock':
            baseline=rows
            ref={c['id']:BENCH['classify'](c,rows[c['id']],[]) for c in cases}
        result=summarize(cases,rows,ref)
        result.update(detail(cases,rows))
        result['multi']=Counter(result['outcomes'][c['id']] for c in cases if len(c['turns'])>1)
        result['single']=Counter(result['outcomes'][c['id']] for c in cases if len(c['turns'])==1)
        result['families']={f:Counter(result['outcomes'][c['id']] for c in cases if c['family']==f)
                            for f in sorted({c['family'] for c in cases})}
        result['first_changes']=first_changes(baseline,rows,result['losses'])
        result['groups']=coverage_groups(folder)
        result['run']=ev.read(folder/'verified.json')
        if not result['run']['counts'].get('recorded'):
            result['median_ms']=median(r['ms'] for replies in rows.values() for r in replies)
        if mode in ('stock',PRIMARY):
            result['responses']=rows
        else:
            result['changed']={k:v for k,v in rows.items() if
                [(r['answer'],r['proposals']) for r in v]!=[
                    (r['answer'],r['proposals']) for r in baseline[k]]}
        indices[mode]=indexed(folder)
        reports[mode]=result
        print(mode,result['current'],'multi',result['multi']['passed'],'gains',len(result['gains']),
              'losses',len(result['losses']),'new wrong',len(result['new_incorrect']),flush=True)
    effects={}
    for label,fn in [('passes',lambda r:r['current']['passed']),
                     ('multi',lambda r:r['multi']['passed']),
                     ('continuation',lambda r:r['turns']['continuation']['passed']),
                     ('wrong',lambda r:r['current']['incorrect']),
                     ('withheld',lambda r:r['current']['withheld'])]:
        effects[label]=contrast({m:fn(r) for m,r in reports.items()})
    comparisons={}
    for seed in SEEDS:
        for a,b in [('base','corrected'),('dialogue','both'),('base','dialogue'),('corrected','both')]:
            left,right=f'{a}{seed}',f'{b}{seed}'
            comparisons[left+' to '+right]=paired(reports[left]['outcomes'],reports[right]['outcomes'])
    primary=family_test(cases,ref,reports[PRIMARY]['outcomes'])
    print('Primary',primary,flush=True)
    return dict(cases=cases,runs=reports,effects=effects,paired=primary,contrasts=comparisons,
                matched=matched(indices,MODES),by_arm={a:matched(indices,[f'{a}{s}' for s in SEEDS]) for a in ARMS})


def historical(batches,refs):
    reference_rows=BENCH['CHECK']['load'](BASE)['phase33',1]
    result=summarize(batches['regression'],reference_rows,refs['regression'])
    if result['outcomes']!=refs['regression']:
        raise ValueError('Baseline log does not reproduce the official corrected reference')
    data={'reference_log':lab.sha(BASE)}
    for suite in ('application','regression'):
        rows=verified(suite,PRIMARY)
        ref=refs[suite]
        report=summarize(batches[suite],rows,ref)
        report['run']=ev.read(FOLDER/f'{suite}-{PRIMARY}'/'verified.json')
        if suite=='application':
            report['responses']=rows
            for name in ('live_new','live_professor'):
                ids=ev.read(prior.ARCHIVE)[name]
                report[name]=paired({k:ref[k] for k in ids},{k:report['outcomes'][k] for k in ids})
        else:
            report['first_changes']=first_changes(reference_rows,rows,report['losses'])
            report['changed']={k:rows[k] for k in ref if ref[k]!=report['outcomes'][k]}
        print(suite,report['current'],len(report['gains']),len(report['losses']),flush=True)
        data[suite]=report
    old=ev.read(prior.ARCHIVE)['browser']['current']
    current=verified('browser',PRIMARY)
    data['browser']=dict(corrected=old,primary=current,
                         gains=sorted(set(old['failed'])-set(current['failed'])),
                         losses=sorted(set(current['failed'])-set(old['failed'])))
    return data


def score():
    lock=check()
    if grid()!=ev.read(DATA/'grid.json'):
        raise ValueError('Training results changed')
    new=fresh(ev.read(FOLDER/'unseen-keys.json'))
    batches,refs=inputs()
    if {k:digest(v) for k,v in batches.items()}!=lock['keys'] or digest(refs)!=lock['references']:
        raise ValueError('Changed reference scores')
    return dict(fresh=new,**historical(batches,refs))


if __name__=='__main__':
    if 'fresh' in sys.argv:
        check()
        fresh(ev.read(FOLDER/'unseen-keys.json'))
    else:
        sft.dump(DATA/'comparison.json',score())
