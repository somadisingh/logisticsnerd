"""Lock and run corrected application tests on disposable local instances."""
from collections import Counter
import os
from pathlib import Path
import subprocess
import sys

from parcel16_data import HERE, CASES, BENCH, key_digest
from parcel16_model import PRIMARY, PATHS, FOLDER, replay, responses
from parcel16_train import (DATA, ROOT, SEEDS, CELLS, CONFIG, sft, ev, lab, checkpoint, digest,
                            order, examples, verify)
import parcel_sft_eval as prior
from parcel_sft_score import audit_calls

ORIGINAL = [f'o{i}_{i}' for i in SEEDS]
EXPANDED = [f'e{i}_{j}' for i,j in CELLS]
MODES = ['stock',PRIMARY,*ORIGINAL,*(m for m in EXPANDED if m!=PRIMARY)]
RUNS = [('fresh',m) for m in MODES]+[(s,PRIMARY) for s in ('application','browser','regression')]
DRIVER = 'scripts/parcel16_model.py'


def inputs():
    batches, refs = prior.suites()
    batches['fresh'] = BENCH['generated'](CASES.name)
    if len(refs['regression'])!=670 or Counter(refs['regression'].values())['passed']!=499:
        raise ValueError('Incorrect reference')
    return batches,refs


def data_check():
    lock = ev.read(DATA/'training-lock.json')
    if lock['baseline']!=verify() or digest(ev.read(DATA/'training.json'))!=lock['examples']:
        raise ValueError('Training data changed')
    for path,check in lock['sources'].items():
        if lab.sha(lab.ROOT/path)!=check:
            raise ValueError('Training source changed '+path)
    return lock


def freeze():
    lock = data_check()
    batches,refs = inputs()
    fresh = batches['fresh']
    if key_digest(fresh)!=lock['cases'] or len(fresh)!=96:
        raise ValueError('Different cases')
    FOLDER.mkdir(parents=True)
    sft.dump(FOLDER/'unseen-keys.json',fresh)
    result = subprocess.check_output([sys.executable, str(HERE/'check-parcel-phase31-keys.py'),
                                      str(FOLDER),'--expected-total','90'],text=True)
    for name,batch in batches.items():
        sft.dump(FOLDER/(name+'.json'),BENCH['questions'](batch))
    scripts = [Path(__file__),lab.ROOT/DRIVER,HERE/'parcel_sft_eval.py',HERE/'parcel_sft_score.py',
               HERE/'parcel16_stats.py',HERE/'parcel16_train.py',HERE/'check-parcel-phase31-keys.py',
               HERE/'benchmark-parcel-phase33.py',HERE/'parcel_sft_model.py',HERE/'parcel-sft.sh',
               HERE/'parcel_sft_grid.py',HERE/'ministral_phase6_sweep.py',DATA/'training-lock.json',
               HERE/'evaluate-semantics.mjs',HERE/'test-parcel-chat.mjs',prior.ARCHIVE]
    sft.dump(DATA/'evaluation-lock.json',dict(keys={k:key_digest(v) for k,v in batches.items()},
             reference=key_digest(refs), oracle=result.strip(), runs=RUNS,
             sources={str(p.relative_to(lab.ROOT)):lab.sha(p) for p in scripts},
             prompts={k:lab.sha(FOLDER/(k+'.json')) for k in batches}))
    print(result,flush=True)


def check_lock():
    data_check()
    lock = ev.read(DATA/'evaluation-lock.json')
    for name,h in lock['sources'].items():
        if lab.sha(lab.ROOT/name)!=h:
            raise ValueError('Changed comparison file '+name)
    for name,h in lock['prompts'].items():
        if lab.sha(FOLDER/(name+'.json'))!=h:
            raise ValueError('Changed questions '+name)
    return lock


def training(dataset):
    rows = examples()
    dev = [r for r in rows if r['split']=='dev']
    train = (ev.read(DATA/'training.json') if dataset=='expanded' else
             [r for r in rows if r['split']=='train'])
    results, starts, schedules = {},{},{}
    for i,j in CELLS:
        mode = f'{dataset[0]}{i}_{j}'
        path = PATHS[mode]
        run = ev.read(path/'run.json')
        trace = ev.read(path/'trace.json')
        valid = ev.read(path/'validation.json')
        expected = order(train,j)
        if not (run['init']==i and run['shuffle']==j and run['training']==digest(train)
                and run['source']==lab.sha(HERE/'parcel16_train.py') and run['dev']==digest(dev)
                and run['protocol']==lab.sha(DATA/'protocol.md') and run['baseline']==verify()
                and run['model']==ev.lines(ev.STOCK)[0]
                and run['recipe']=={k:v for k,v in CONFIG.items() if k!='seed'}
                and run['order']==digest(expected) and [s['id'] for s in trace['steps']]==expected
                and [r['id'] for r in valid]==[r['id'] for r in dev]
                and all(r['ok']==(r['answer']==d['target']) for r,d in zip(valid,dev,strict=True))
                and starts.setdefault(i,run['initialization'])==run['initialization']
                and schedules.setdefault(j,run['order'])==run['order']):
            raise ValueError('Training grid mismatch '+mode)
        results[mode] = dict(initialization=run['initialization'], order=run['order'],
                             weights=checkpoint(path), trace=trace, validation=valid,
                             dev_passed=sum(r['ok'] for r in valid), parity=run['parity'])
    if len(set(starts.values()))!=3 or len(set(schedules.values()))!=3 or len(
            {r['weights'] for r in results.values()})!=9:
        raise ValueError('Incomplete factorial design')
    return results


def lock_models():
    check_lock()
    grid = training('original') | training('expanded')
    for i,j in CELLS:
        if grid[f'e{i}_{j}']['initialization']!=grid[f'o{i}_{j}']['initialization']:
            raise ValueError('Initialization changed across datasets')
    sft.dump(DATA/'grid.json',grid)
    print('All checkpoints checked',flush=True)


def verify_run(suite,mode):
    folder = FOLDER/(suite+'-'+mode)
    cache = responses(suite,mode)
    if suite=='browser':
        prior.browser_score(folder)
    else:
        rows,_ = prior.read_run(folder,replay_modes=(mode,) if cache else ())
        audit_calls(folder,rows)
    calls = ev.lines(folder/'calls.jsonl')
    for r in calls:
        if (r['source']=='adapted')!=(r['coverage'] and mode!='stock'):
            raise ValueError('Invalid specialization')
        if r['source']=='recorded' and (r['coverage'] or r['digest'] not in cache
                                        or r['decision']!=cache[r['digest']]):
            raise ValueError('Unmatched recorded decision')
    return dict(weights=checkpoint(PATHS[mode]) if mode!='stock' else 'stock',
                calls=lab.sha(folder/'calls.jsonl'), log=lab.sha(folder/'run.log'),
                counts=Counter(r['source'] for r in calls))


def run():
    check_lock()
    if not (DATA/'grid.json').exists():
        lock_models()
    grid = ev.read(DATA/'grid.json')
    for suite,mode in RUNS:
        folder = FOLDER/(suite+'-'+mode)
        check_lock()
        if mode!='stock' and checkpoint(PATHS[mode])!=grid[mode]['weights']:
            raise ValueError('Checkpoint mismatch')
        if (folder/'verified.json').exists():
            if ev.read(folder/'verified.json')!=verify_run(suite,mode):
                raise ValueError('Run changed')
            continue
        prior.run_application(suite,mode,FOLDER,DRIVER)
        sft.dump(folder/'verified.json',verify_run(suite,mode))


if __name__=='__main__':
    os.chdir(lab.ROOT)
    {'freeze':freeze,'run':run,'check':check_lock}[sys.argv[1]]()
