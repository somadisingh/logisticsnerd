"""Prepare the independent evaluation inputs before loading an experiment model."""
from collections import Counter
from pathlib import Path
import subprocess
import sys

from parcel5_context_data import REPORT, FOLDER, additions, history, overlap, HERE, digest, trial, ev, lab, save
from parcel5_context_conversations import cases as conversations
from parcel5_context_singles import cases as singles


def holdout():
    cases=conversations()+singles()
    texts={f"{c['id']}.{i}":q for c in cases for i,q in enumerate(c['turns'])}
    if (len({c['id'] for c in cases})!=96 or len(texts)!=len(set(texts.values())) or
        any(len(c['turns'])!=len(c['checks']) for c in cases if 'control' not in c) or
        len({c['family'] for c in cases})!=24):
        raise ValueError('Unpaired questions or reused texts')
    return cases,texts


def freeze():
    trial.check()
    cases,texts=holdout()
    prior=history()
    train=additions()
    checks=dict(historical_turns=len(prior),test_vs_history=overlap(texts,prior),
                test_vs_additions=overlap(texts,train.values()),train_vs_history=overlap(train,prior))
    FOLDER.mkdir(parents=True,exist_ok=True)
    save(FOLDER/'unseen-keys.json',cases)
    save(FOLDER/'fresh.json',trial.BENCH['questions'](cases))
    ref=ev.read(trial.FOLDER/'regression.json')
    save(FOLDER/'regression.json',ref)
    count=sum(k['expected'] is not None for c in cases for k in c.get('checks',[]))
    out=subprocess.check_output([sys.executable,str(HERE/'check-parcel-phase31-keys.py'),str(FOLDER),
                                 '--expected-total',str(count)],text=True)
    print(out,checks,flush=True)
    files=[Path(__file__),HERE/'parcel5_context_conversations.py',HERE/'parcel5_context_singles.py',
           HERE/'parcel-sft16-cases.py',HERE/'check-parcel-phase31-keys.py',
           HERE/'benchmark-parcel-phase33.py',HERE/'parcel5_context_data.py',REPORT/'relations.json',
           REPORT/'followups.json',REPORT/'protocol.md',trial.DATA/'evaluation-lock.json']
    lock=dict(baseline=trial.verify(),scenarios=len(cases),turns=len(texts),families=Counter(c['family'] for c in cases),
              split=checks,keys=digest(cases),oracle=out.strip(),
              prompts={k:lab.sha(FOLDER/(k+'.json')) for k in ('fresh','regression')},
              sources={str(p.relative_to(lab.ROOT)):lab.sha(p) for p in files})
    save(REPORT/'holdout-lock.json',lock)


def check():
    trial.check()
    lock=ev.read(REPORT/'holdout-lock.json')
    if (lock['baseline']!=trial.verify() or any(lab.sha(lab.ROOT/p)!=h for p,h in lock['sources'].items())
        or any(lab.sha(FOLDER/(k+'.json'))!=h for k,h in lock['prompts'].items())
        or digest(ev.read(FOLDER/'unseen-keys.json'))!=lock['keys']
        or ev.read(FOLDER/'regression.json')!=ev.read(trial.FOLDER/'regression.json')):
        raise ValueError('Held-out data changed')
    return lock


if __name__=='__main__':
    freeze()
    check()
