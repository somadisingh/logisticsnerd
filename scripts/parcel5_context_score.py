"""Paired Phase 5 results. Only the scorer has access to outcomes and answer keys."""
from collections import Counter
from itertools import zip_longest

from parcel16_batch_score import BASE, detail, indexed
from parcel16_score import matched
from parcel16_stats import paired as family_test
from parcel_sft_score import summarize, paired
from parcel5_context_eval import FOLDER, MODES, NEW, OLD, REPORT, trial, save, digest, ev, verified, check
from parcel5_context_regression import score as prior_scores


def first_change(before,after):
    for turn,(a,b) in enumerate(zip(before,after,strict=True),1):
        for left,right in zip_longest(a['proposals'],b['proposals'],fillvalue={}):
            if left!=right:
                fields=[key for key in sorted(set(left)|set(right)) if left.get(key)!=right.get(key)]
                return dict(turn=turn,fields=fields,before=left,after=right)
    return dict(fields=['unchanged proposals'])


def changed(ref,report,baseline,rows):
    return {key:dict(before=ref[key],after=outcome,first=first_change(baseline[key],rows[key]))
            for key,outcome in report['outcomes'].items() if ref[key]!=outcome}


def fresh():
    check()
    cases=ev.read(FOLDER/'unseen-keys.json')
    runs={}
    indices={}
    for mode in MODES:
        receipt,rows=verified('fresh',mode)
        if mode=='stock':
            baseline=rows
            ref={c['id']:trial.BENCH['classify'](c,rows[c['id']],[]) for c in cases}
        r=summarize(cases,rows,ref)
        r.update(detail(cases,rows))
        r['run']=receipt
        r['outcome_changes']=changed(ref,r,baseline,rows)
        r['single']=Counter(r['outcomes'][c['id']] for c in cases if len(c['turns'])==1)
        r['multi']=Counter(r['outcomes'][c['id']] for c in cases if len(c['turns'])>1)
        r['responses']=rows
        if mode!='stock':
            r['paired']=family_test(cases,ref,r['outcomes'])
            r['turn_changes']={key:[dict(turn=i,before=x,after=y)
                for i,(x,y) in enumerate(zip(runs['stock']['steps'][key],steps,strict=True),1) if x!=y]
                for key,steps in r['steps'].items() if runs['stock']['steps'][key]!=steps}
        indices[mode]=indexed(FOLDER/f'fresh-{mode}')
        runs[mode]=r
        print('fresh',mode,r['current'],'multi',r['multi']['passed'],
              'followup',r['turns']['continuation']['passed'],flush=True)
    contrasts={new:paired(runs[old]['outcomes'],runs[new]['outcomes']) for old,new in zip(OLD,NEW,strict=True)}
    return dict(cases=cases,runs=runs,contrasts=contrasts,matched=matched(indices,MODES))


def regression():
    plan=check()
    previous=prior_scores()
    if digest(previous)!=digest(ev.read(REPORT/'regression.json')):
        raise ValueError('Prior results changed')
    batches,refs=trial.inputs()
    cases,ref=batches['regression'],refs['regression']
    baseline=trial.BENCH['CHECK']['load'](BASE)['phase33',1]
    runs={}
    contrasts={}
    for old,mode in zip(OLD,NEW,strict=True):
        receipt,rows=verified('regression',mode)
        r=summarize(cases,rows,ref)
        r['run']=receipt
        r['outcome_changes']=changed(ref,r,baseline,rows)
        r['changed']={key:rows[key] for key in r['outcome_changes']}
        contrasts[mode]=paired(previous['runs'][old]['outcomes'],r['outcomes'])
        runs[mode]=r
        print('regression',mode,r['current'],'gains/losses/new wrong',
              len(r['gains']),len(r['losses']),len(r['new_incorrect']),flush=True)
    common={k:sorted(set.intersection(*(set(r[k]) for r in runs.values())))
            for k in ('gains','losses','new_incorrect')}
    return dict(baseline=plan['baseline'],reference=Counter(ref.values()),runs=runs,
                common=common,contrasts=contrasts)


if __name__=='__main__':
    save(REPORT/'fresh.json',fresh())
    save(REPORT/'joint-regression.json',regression())
