"""Isolated supervised trial. The frozen inventory weights are never loaded by fit()."""
from collections import Counter
import hashlib
import inspect
import math
from pathlib import Path
import shutil
import sys
from time import monotonic

from parcel5_context_data import REPORT as PRIOR, WORK as PREV_WORK, checked, trial, save
from parcel5_context_train import ADAM, CONFIG, encode, sweep
from parcel_dialogue_train import HERE, lab, ev, sft, digest, checkpoint

REPORT=PRIOR.parent/'parcel-sft16-split'
WORK=PREV_WORK.parent/REPORT.name
FOLDER=WORK/'evaluation'
SEED=109
ORIGINAL=trial.PATHS[f'both{SEED}']
COVERAGE=WORK/'frozen-coverage'
RELATION=WORK/'relation'
FILES=('adapter_config.json','adapters.safetensors','trace.json','run.json','validation.json')


def fingerprints(folder):
    return {n:lab.sha(folder/n) for n in FILES}


def freeze():
    from parcel5_context_eval import check, training
    prior=check()
    saved=ev.read(PRIOR/'regression.json')['runs']['both109']
    grid=ev.read(PRIOR/'grid.json')
    if (training.grid()!=grid or trial.grid()!=ev.read(trial.DATA/'grid.json') or
        saved['run']!=ev.read(trial.FOLDER/'regression-both109'/'verified.json') or
        saved['run']['weights']!=prior['checkpoints']['both109'] or
        checkpoint(ORIGINAL)!=saved['run']['weights']):
        raise ValueError('Coverage origin mismatch')
    trial.verified('regression','both109')
    COVERAGE.mkdir(parents=True,exist_ok=True)
    for name in FILES:
        dest=COVERAGE/name
        if not dest.exists():
            shutil.copyfile(ORIGINAL/name,dest)
            dest.chmod(0o444)
    if fingerprints(ORIGINAL)!=fingerprints(COVERAGE):
        raise ValueError('Frozen adapter is not identical')
    rows=checked()
    train=[r for r in rows if set(r['target'])=={'relation'}]
    ids={r['id'] for r in train}
    joint=grid['joint109']
    groups=[[r['id'] for r in g if r['id'] in ids] for g in joint['trace']['steps']]
    if (len(train)!=112 or len(ids)!=len(train) or any(len(g)!=2 for g in groups)
            or sorted(k for g in groups for k in g)!=sorted(ids)
            or len({r['prompt'] for r in train})!=1 or len({digest(r['schema']) for r in train})!=1):
        raise ValueError('Invalid relation subset or pairing')
    files=[Path(__file__),REPORT/'protocol.md',PRIOR/'training-lock.json',PRIOR/'grid.json',
           PRIOR/'evaluation-lock.json',PRIOR/'regression.json',HERE/'parcel-sft.sh',
           HERE/'parcel_sft_grid.py',Path(sweep.__file__),HERE/'parcel_sft_model.py']
    meta=dict(seed=SEED,baseline=trial.verify(),original=str(ORIGINAL.relative_to(lab.ROOT)),
              coverage=fingerprints(COVERAGE),counts=saved['current'],training=digest(train),
              classes=Counter(r['target']['relation'] for r in train),groups=groups,
              initialization=joint['run']['initialization'],adam=joint['run']['adam'],
              optimizer_source=joint['run']['optimizer_source'],
              sources={str(p.relative_to(lab.ROOT)):lab.sha(p) for p in files})
    save(REPORT/'training.json',train)
    save(REPORT/'training-lock.json',meta)
    print('Frozen',verify()['coverage']['adapters.safetensors'],meta['counts'],meta['classes'],flush=True)


def verify():
    lock=ev.read(REPORT/'training-lock.json')
    if (lock['baseline']!=trial.verify() or lock['seed']!=SEED or lock['adam']!=ADAM
        or fingerprints(COVERAGE)!=lock['coverage'] or fingerprints(ORIGINAL)!=lock['coverage']
        or any((COVERAGE/n).stat().st_mode & 0o222 for n in FILES)
        or digest(ev.read(REPORT/'training.json'))!=lock['training']
        or any(lab.sha(lab.ROOT/k)!=v for k,v in lock['sources'].items())):
        raise ValueError('Frozen coverage, training inputs or source changed')
    return lock


def verify_model():
    lock=verify()
    trace=ev.read(RELATION/'trace.json')
    meta=ev.read(RELATION/'run.json')
    if (meta['initialization']!=lock['initialization'] or meta['seed']!=lock['seed']
        or meta['lock']!=lab.sha(REPORT/'training-lock.json') or meta['adam']!=lock['adam']
        or [[row['id'] for row in step] for step in trace['steps']]!=lock['groups']
        or len(trace['update_norms'])!=len(lock['groups'])
        or not all(0<x<math.inf for x in trace['update_norms'])
        or not all(math.isfinite(x['loss']) for g in trace['steps'] for x in g)
        or ev.read(RELATION/'adapter_config.json')!=ev.read(COVERAGE/'adapter_config.json')
        or checkpoint(RELATION)==checkpoint(COVERAGE)):
        raise ValueError('Conversation checkpoint validation failed')
    return dict(run=meta,trace=trace,relation=checkpoint(RELATION),coverage=checkpoint(COVERAGE))


def fit():
    import mlx.core as mx
    import mlx.nn as nn
    import mlx.optimizers as optim
    from mlx.utils import tree_flatten, tree_map
    from mlx_lm.tuner.utils import linear_to_lora_layers
    start=monotonic()
    lock=verify()
    train=ev.read(REPORT/'training.json')
    config=sweep.configuration(CONFIG)
    depth=CONFIG['depth']
    if lab.sha(Path(inspect.getfile(optim.Adam)))!=lock['optimizer_source']:
        raise ValueError('Optimizer source changed')
    model,tok=sft.load(41)
    model.eval()
    print('Stock base loaded. Preparing',len(train),'reference decisions.',flush=True)
    encoded=[encode(tok,r) for r in train]
    cache=sweep.features(model,encoded,{depth})
    checks=sweep.parity(model,encoded,cache,{depth})
    mx.random.seed(SEED)
    model.freeze()
    linear_to_lora_layers(model,depth,config['lora_parameters'])
    weights=dict(tree_flatten(model.trainable_parameters()))
    if len(weights)!=2*depth*len(config['lora_parameters']['keys']) or any(
            not k.endswith(('.lora_a','.lora_b')) for k in weights):
        raise ValueError('Unexpected base or adapter weights')
    h=hashlib.sha256()
    for name,tensor in sorted(weights.items()):
        h.update(name.encode())
        h.update(memoryview(tensor.astype(mx.float32)).tobytes())
    if h.hexdigest()!=lock['initialization']:
        raise ValueError('Unmatched initialization')
    RELATION.mkdir()
    save(RELATION/'run.json',dict(lock=lab.sha(REPORT/'training-lock.json'),seed=SEED,
         initialization=h.hexdigest(),adam=ADAM,parity=checks,training=lock['training']))
    optimizer=optim.Adam(**ADAM)
    grad=nn.value_and_grad(model,lambda net,*batch:sweep.objective(net,*batch,depth))
    model.train()
    mx.reset_peak_memory()
    steps,norms=[],[]
    print('Parity and initial tensors verified.',flush=True)
    for group in lock['groups']:
        records=[]
        accum=None
        for key in group:
            states,positions,labels=cache[key]
            loss,g=grad(model,states[depth],positions,labels)
            g32=tree_map(lambda a:a.astype(mx.float32),g)
            accum=g32 if accum is None else tree_map(lambda a,b:a+b,accum,g32)
            mx.eval(accum,loss)
            if not math.isfinite(loss.item()):
                raise ValueError('Non-finite loss')
            records.append(dict(id=key,loss=loss.item(),tokens=labels.size))
        before=dict(tree_flatten(model.trainable_parameters()))
        optimizer.update(model,tree_map(lambda a,b:(a/len(group)).astype(b.dtype),accum,g))
        mx.eval(model.trainable_parameters(),optimizer.state)
        diff=[mx.square(t.astype(mx.float32)-before[k].astype(mx.float32)).sum()
              for k,t in tree_flatten(model.trainable_parameters())]
        norm=mx.sqrt(mx.stack(diff).sum()).item()
        if not 0<norm<math.inf:
            raise ValueError('Invalid parameter update')
        steps.append(records)
        norms.append(norm)
        print(f"Step {len(steps)}/{len(lock['groups'])} loss {sum(v['loss'] for v in records)/len(group):.6f} update {norm:.6g}",flush=True)
    file=RELATION/'adapters.safetensors'
    mx.save_safetensors(str(file),dict(tree_flatten(model.trainable_parameters())))
    save(RELATION/'adapter_config.json',config)
    save(RELATION/'trace.json',dict(steps=steps,update_norms=norms,elapsed=monotonic()-start,
         peak_bytes=mx.get_peak_memory(),parameters=sum(v.size for v in weights.values()),
         adapter=lab.sha(file),config=lab.sha(RELATION/'adapter_config.json')))
    save(REPORT/'checkpoint.json',verify_model())
    print('Reference adapter verified. Frozen coverage unchanged.',flush=True)


if __name__=='__main__':
    {'freeze':freeze,'train':fit,'verify':verify_model}[sys.argv[1]]()
