"""Validate independent references and export only blind prompts to the isolated runner."""
from collections import Counter
from pathlib import Path
import subprocess
import sys

from parcel5_context_data import history, additions, overlap, RELATIONS, old
from parcel5_split_train import HERE, REPORT, WORK, FOLDER, PREV_WORK, verify, trial, save, ev, lab, digest
from parcel5_split_revisions import cases as revisions
from parcel5_split_transitions import cases as transitions


def inputs():
    cases=revisions()+transitions()
    prompts=trial.BENCH['questions'](cases)
    direct=ev.read(REPORT/'contrast.json')
    labels=Counter(r['relation'] for r in direct)
    if labels!={'independent':16,'ambiguous':16,'continuation':16}:
        raise ValueError('Unbalanced direct test')
    families={r['family'] for r in direct}
    for f in families:
        group=[r for r in direct if r['family']==f]
        if (len(group)!=3 or len({r['relation'] for r in group})!=3 or
                len({r['previousRequest'] for r in group})!=1):
            raise ValueError('Unpaired direct test')
    blind=old.node(RELATIONS,[dict(id=str(i),previousRequest=r['previousRequest'],question=r['question'])
                               for i,r in enumerate(direct)])
    texts={f"{c['id']}/{i}":q for c in prompts for i,q in enumerate(c['turns'])}
    if (len(set(texts.values()))!=len(texts) or len({c['id'] for c in cases})!=48 or
            len(cases)!=48 or any(len(c['checks'])!=len(c['turns']) for c in cases)):
        raise ValueError('Missing or repeated prompts')
    diag={f'{i}/{field}':r[field] for i,r in enumerate(direct) for field in ('previousRequest','question')}
    prior=history()+list(additions().values())+[q for c in ev.read(PREV_WORK/'evaluation/fresh.json') for q in c['turns']]
    checks=dict(prior=len(prior),app=overlap(texts,prior),direct=overlap(diag,prior),
                direct_vs_app=overlap(diag,texts.values()))
    return cases,prompts,blind,checks


def freeze():
    source=verify()
    cases,prompts,blind,checks=inputs()
    FOLDER.mkdir(exist_ok=True,parents=True)
    files=[Path(__file__),REPORT/'contrast.json',REPORT/'contrast.md',HERE/'parcel5_split_revisions.py',
           HERE/'parcel5_split_transitions.py',HERE/'parcel5_context_conversations.py',RELATIONS,
           HERE/'check-parcel-phase31-keys.py',HERE/'benchmark-parcel-phase33.py']
    for name,obj in [('unseen-keys',cases),('fresh',prompts),('blind',blind),
                     ('regression',ev.read(trial.FOLDER/'regression.json')),
                     ('application',ev.read(trial.FOLDER/'application.json'))]:
        save(FOLDER/(name+'.json'),obj)
        files.append(FOLDER/(name+'.json'))
    n=sum(k['expected'] is not None for c in cases for k in c['checks'])
    result=subprocess.check_output([sys.executable,str(HERE/'check-parcel-phase31-keys.py'),str(FOLDER),
                                    '--expected-total',str(n)],text=True)
    save(REPORT/'holdout-lock.json',dict(baseline=source['baseline'],oracle=result.strip(),overlap=checks,
         scenarios=len(cases),turns=sum(len(c['turns']) for c in cases),direct=len(blind),
         families=Counter(c['family'] for c in cases),keys=digest(cases),
         sources={str(f.relative_to(lab.ROOT)):lab.sha(f) for f in files}))
    print(result.strip(),checks,flush=True)


if __name__=='__main__':
    freeze()
