"""Run all matched batch seeds through the locked Phase 5 application harness."""
from pathlib import Path
import sys

from parcel16_batch import checked, batches, digest, examples
from parcel16_model import FOLDER, PATHS, ROOT, DATA, serve, checkpoint, ev, sft
from parcel16_eval import SEEDS, prior, verify_run

ARMS = {f'b{i}_{i}':ROOT/'batch'/str(i) for i in SEEDS}
PRIMARY = next(iter(ARMS))
RUNS = [('fresh',m) for m in ARMS] + [(s,PRIMARY) for s in ('application','browser','regression')]


def grid():
    rows = checked()
    dev = [r for r in examples() if r['split']=='dev']
    result = {}
    for seed, (mode, folder) in zip(SEEDS, ARMS.items(), strict=True):
        meta = ev.read(folder/'run.json')
        trace = ev.read(folder/'trace.json')
        valid = ev.read(folder/'validation.json')
        original = ev.read(ROOT/'original'/f'{seed}-{seed}'/'run.json')
        order = batches(rows,seed)
        if (meta['initialization']!=original['initialization'] or meta['seed']!=seed
                or meta['recipe']!=original['recipe'] or meta['batch']!=6
                or meta['train']!=digest(rows) or meta['dev']!=digest(dev)
                or meta['order']!=digest(order)
                or [[r['id'] for r in group] for group in trace['steps']]!=order
                or any(r['id']!=d['id'] or r['ok']!=(r['answer']==d['target'])
                       for r,d in zip(valid,dev,strict=True))):
            raise ValueError('Inconsistent run '+mode)
        result[mode] = dict(weights=checkpoint(folder),run=meta,trace=trace,validation=valid,
                            dev_passed=sum(r['ok'] for r in valid))
    for field in ('initialization','order'):
        if len({r['run'][field] for r in result.values()})!=len(SEEDS):
            raise ValueError('Repeated '+field)
    return result


def run():
    models = grid()
    path = DATA/'batch-grid.json'
    if not path.exists():
        sft.dump(path,models)
    if models!=ev.read(path):
        raise ValueError('Checkpoints changed')
    for suite,mode in RUNS:
        checked()
        folder = FOLDER/(suite+'-'+mode)
        if (folder/'verified.json').exists():
            if ev.read(folder/'verified.json')!=verify_run(suite,mode):
                raise ValueError('Edited comparison')
            continue
        prior.run_application(suite,mode,FOLDER,'scripts/parcel16_batch_eval.py')
        sft.dump(folder/'verified.json',verify_run(suite,mode))


if __name__=='__main__':
    PATHS.update(ARMS)
    if len(sys.argv)==1:
        run()
    else:
        serve(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3]))
