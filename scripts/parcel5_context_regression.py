"""Extend the locked dialogue trial to the remaining seeds, without changing its protocol or inputs."""
from collections import Counter
from pathlib import Path
import sys

import parcel_dialogue_eval as trial
from parcel16_batch_score import BASE, first_changes
from parcel_sft_score import summarize
from parcel_dialogue_train import DATA, ROOT, SEEDS, digest, ev, lab, sft, checkpoint

REPORT=DATA.parent/'parcel-sft16-context'
WORK=ROOT.parent/REPORT.name
MODES=tuple('both'+str(seed) for seed in SEEDS)


def prepare():
    lock=trial.check()
    grid=trial.grid()
    if grid!=ev.read(DATA/'grid.json'):
        raise ValueError('Changed training grid')
    plan=dict(trial=lab.sha(DATA/'evaluation-lock.json'),baseline=lock['baseline'],
              cases=lock['keys']['regression'],prompts=lock['prompts']['regression'],
              reference_log=lab.sha(BASE),script=lab.sha(Path(__file__)),
              checkpoints={m:grid[m]['weights'] for m in MODES})
    if plan['reference_log']!=ev.read(DATA/'comparison.json')['reference_log']:
        raise ValueError('Different reference log')
    path=REPORT/'regression-lock.json'
    if not path.exists():
        sft.dump(path,plan)
    if ev.read(path)!=plan:
        raise ValueError('Regression extension changed')
    return plan


def run():
    plan=prepare()
    for mode in MODES:
        trial.check()
        if checkpoint(trial.PATHS[mode])!=plan['checkpoints'][mode]:
            raise ValueError('Checkpoint mismatch')
        dest=trial.FOLDER/('regression-'+mode)
        if not (dest/'verified.json').exists():
            if mode==trial.PRIMARY:
                raise ValueError('Missing preselected run')
            trial.prior.run_application('regression',mode,trial.FOLDER,trial.DRIVER)
            sft.dump(dest/'verified.json',trial.audit('regression',mode)[0])
        rows=trial.verified('regression',mode)
        print(mode,len(rows),'verified',flush=True)


def score():
    plan=prepare()
    batches,refs=trial.inputs()
    cases,reference=batches['regression'],refs['regression']
    if digest(cases)!=plan['cases'] or digest(refs)!=trial.check()['references']:
        raise ValueError('Changed regression keys')
    original=trial.BENCH['CHECK']['load'](BASE)['phase33',1]
    if summarize(cases,original,reference)['outcomes']!=reference:
        raise ValueError('Reference list does not reproduce')
    results={}
    for mode in MODES:
        rows=trial.verified('regression',mode)
        report=summarize(cases,rows,reference)
        report['first_changes']=first_changes(original,rows,report['losses'])
        report['changed']={i:rows[i] for i in reference if reference[i]!=report['outcomes'][i]}
        report['run']=ev.read(trial.FOLDER/f'regression-{mode}'/'verified.json')
        if mode==trial.PRIMARY and digest(report)!=digest(ev.read(DATA/'comparison.json')['regression']):
            raise ValueError('Seed 41 scoring changed')
        results[mode]=report
        print(mode,report['current'],'gains/losses/new incorrect',
              [len(report[k]) for k in ('gains','losses','new_incorrect')],flush=True)
    common={k:sorted(set.intersection(*(set(r[k]) for r in results.values())))
            for k in ('gains','losses','new_incorrect')}
    return dict(plan=plan,reference=Counter(reference.values()),runs=results,common=common)


def save(path,obj):
    if not path.exists():
        sft.dump(path,obj)
    if digest(ev.read(path))!=digest(obj):
        raise ValueError('Saved result failed verification')


if __name__=='__main__':
    if 'run' in sys.argv:
        run()
    save(REPORT/'regression.json',score())
