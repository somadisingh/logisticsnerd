"""Lock the full 2 x 2 comparison and run on isolated copies of the corrected app."""
from collections import Counter
from pathlib import Path
import subprocess
import sys

from parcel16_eval import BENCH, prior, verify, audit_calls
from parcel_dialogue_data import NEW_CASES
from parcel_dialogue_model import FOLDER, responses
from parcel_dialogue_train import (DATA, HERE, ROOT, CONFIG, ARMS, SEEDS, PATHS, PRIMARY,
                                   base, dataset, digest, ev, examples, lab, sft, checkpoint)

DRIVER='scripts/parcel_dialogue_model.py'
MODES=['stock',PRIMARY,*[mode for mode in PATHS if mode!=PRIMARY]]
RUNS=[('fresh',m) for m in MODES]+[(s,PRIMARY) for s in ('application','browser','regression')]


def inputs():
    cases,refs=prior.suites()
    cases['fresh']=BENCH['generated'](NEW_CASES.name)
    if len(refs['regression'])!=670 or Counter(refs['regression'].values())['passed']!=499:
        raise ValueError('Incorrect reference')
    return cases,refs


def freeze():
    prior.check_lock()
    cases,refs=inputs()
    fresh=cases['fresh']
    turns=sum(len(c['turns']) for c in fresh)
    numeric=sum(s['expected'] is not None for c in fresh for s in c.get('checks',[]))
    if len({c['id'] for c in fresh})!=len(fresh) or not all(c.get('family') for c in fresh):
        raise ValueError('Incomplete case metadata')
    FOLDER.mkdir(parents=True,exist_ok=True)
    keys=FOLDER/'unseen-keys.json'
    if not keys.exists():
        sft.dump(keys,fresh)
    if fresh!=ev.read(keys):
        raise ValueError('Different references')
    result=subprocess.check_output([sys.executable,str(HERE/'check-parcel-phase31-keys.py'),
                                    str(FOLDER),'--expected-total',str(numeric)],text=True)
    for name,batch in cases.items():
        sft.dump(FOLDER/(name+'.json'),BENCH['questions'](batch))
    files=[Path(__file__),lab.ROOT/DRIVER,NEW_CASES,DATA/'protocol.md',
           HERE/'parcel_dialogue_train.py',HERE/'parcel_dialogue_data.py',
           HERE/'parcel_dialogue_score.py',HERE/'parcel_dialogue_reproduce.py',
           HERE/'parcel16_batch_score.py',HERE/'parcel16_model.py',HERE/'parcel16_batch_eval.py',
           HERE/'parcel16_score.py',HERE/'parcel16_stats.py',HERE/'parcel_sft_eval.py',
           HERE/'parcel_sft_score.py',HERE/'check-parcel-phase31-keys.py',prior.ARCHIVE,
           base.DATA/'batch-grid.json',base.DATA/'batch-lock.json']
    info=dict(baseline=verify(),runs=RUNS,sources={str(p.relative_to(lab.ROOT)):lab.sha(p) for p in files},
              prompts={k:lab.sha(FOLDER/(k+'.json')) for k in cases},
              keys={k:digest(v) for k,v in cases.items()},references=digest(refs),oracle=result.strip(),
              scenarios=len(fresh),turns=turns,families=Counter(c['family'] for c in fresh))
    sft.dump(DATA/'evaluation-lock.json',info)
    print(len(fresh),turns,result,flush=True)


def check():
    lock=ev.read(DATA/'evaluation-lock.json')
    if (lock['baseline']!=verify() or any(lab.sha(lab.ROOT/f)!=h for f,h in lock['sources'].items()) or
            any(lab.sha(FOLDER/(name+'.json'))!=h for name,h in lock['prompts'].items()) or
            digest(ev.read(FOLDER/'unseen-keys.json'))!=lock['keys']['fresh'] or
            digest(RUNS)!=digest(lock['runs'])):
        raise ValueError('Comparison lock mismatch')
    return lock


def grid():
    lock=check()
    if ev.read(DATA/'training-lock.json')['split']['test']!=lock['keys']['fresh']:
        raise ValueError('Training audit used another holdout')
    proof=ev.read(DATA/'reproduction.json')
    if (proof['matched_updates']!=48 or proof['matched_tensors']!=96 or
            proof['original']!=checkpoint(PATHS[f'base{SEEDS[0]}']) or
            proof['copy']!=checkpoint(ROOT/'replication'/str(SEEDS[0])) or
            proof['source']!=lab.sha(HERE/'parcel_dialogue_reproduce.py')):
        raise ValueError('Missing uncorrected replication')
    rows={n:dataset(n) for n in ('base','dialogue')}
    dev=[r for r in examples() if r['split']=='dev']
    results={}
    for seed in SEEDS:
        control=ev.read(PATHS[f'base{seed}']/'run.json')
        for arm in ARMS:
            mode=f'{arm}{seed}'
            path=PATHS[mode]
            data=rows['dialogue' if arm in ('dialogue','both') else 'base']
            schedule=base.batches(data,seed)
            trace=ev.read(path/'trace.json')
            meta=ev.read(path/'run.json')
            valid=ev.read(path/'validation.json')
            if (meta['seed']!=seed or meta['batch']!=6 or meta['train']!=digest(data) or
                    meta['dev']!=digest(dev) or meta['order']!=digest(schedule) or
                    any(meta[k]!=control[k] for k in ('initialization','recipe','order')) or
                    [[r['id'] for r in batch] for batch in trace['steps']]!=schedule or
                    any(r['id']!=d['id'] or r['ok']!=(r['answer']==d['target'])
                        for r,d in zip(valid,dev,strict=True))):
                raise ValueError('Unmatched training run '+mode)
            if arm!='base':
                adam=dict(learning_rate=CONFIG['rate'],betas=[.9,.999],eps=1e-8,
                          bias_correction=arm in ('corrected','both'))
                if (meta['adam']!=adam or meta['optimizer_source']!=proof['optimizer'] or
                        len(trace['update_norms'])!=len(schedule) or
                        meta['protocol']!=lab.sha(DATA/'protocol.md') or
                        meta['source']!=lab.sha(HERE/'parcel_dialogue_train.py')):
                    raise ValueError('Different recipe '+mode)
            if arm in ('corrected','both'):
                peer='base' if arm=='corrected' else 'dialogue'
                if results[f'{peer}{seed}']['trace']['steps'][0]!=trace['steps'][0]:
                    raise ValueError('Pre-update mismatch '+mode)
            results[mode]=dict(weights=checkpoint(path),run=meta,trace=trace,validation=valid,
                               dev_passed=sum(r['ok'] for r in valid))
    if (len({r['weights'] for r in results.values()})!=len(PATHS) or
            len({r['run']['optimizer_source'] for r in results.values() if 'adam' in r['run']})!=1):
        raise ValueError('Unexpected duplicate checkpoint or changed optimizer source')
    return results


def audit(suite,mode):
    folder=FOLDER/f'{suite}-{mode}'
    cache=responses(suite,mode)
    if suite=='browser':
        rows=prior.browser_score(folder)
    else:
        rows,_=prior.read_run(folder,replay_modes=(mode,) if cache else ())
        audit_calls(folder,rows)
    calls=ev.lines(folder/'calls.jsonl')
    for c in calls:
        if ((c['source']=='adapted')!=(c['coverage'] and mode!='stock') or
                (c['source']=='recorded' and (c['coverage'] or c['digest'] not in cache or
                                             cache[c['digest']]!=c['decision']))):
            raise ValueError('Wrong model provenance')
    record=dict(weights='stock' if mode=='stock' else checkpoint(PATHS[mode]),
                calls=lab.sha(folder/'calls.jsonl'),log=lab.sha(folder/'run.log'),
                counts=Counter(c['source'] for c in calls))
    return record,rows


def verified(suite,mode):
    record,rows=audit(suite,mode)
    if ev.read(FOLDER/f'{suite}-{mode}'/'verified.json')!=record:
        raise ValueError('Transcript changed')
    return rows


def run():
    results=grid()
    path=DATA/'grid.json'
    if not path.exists():
        sft.dump(path,results)
    if ev.read(path)!=results:
        raise ValueError('Checkpoint change')
    for suite,mode in RUNS:
        check()
        if mode!='stock' and checkpoint(PATHS[mode])!=results[mode]['weights']:
            raise ValueError('Adapter changed')
        output=FOLDER/f'{suite}-{mode}'/'verified.json'
        if output.exists():
            verified(suite,mode)
            continue
        prior.run_application(suite,mode,FOLDER,DRIVER)
        sft.dump(output,audit(suite,mode)[0])


if __name__=='__main__':
    {'freeze':freeze,'run':run,'check':check}[sys.argv[1]]()
