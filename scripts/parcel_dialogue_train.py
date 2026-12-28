"""Offline paired Adam trial on the frozen Phase 5 input format."""
from collections import Counter
import gc
import hashlib
import inspect
import math
from pathlib import Path
import sys
from time import monotonic

import parcel16_batch as base
from parcel16_batch_eval import grid as old_grid, ARMS as old_paths
from parcel16_train import (CONFIG, SEEDS, checkpoint, digest, encode, evaluate, ev, examples, lab, sft, sweep)

DATA = base.DATA.parent/'parcel-sft16-dialogue'
ROOT = base.ROOT.parent/DATA.name
HERE = Path(__file__).resolve().parent
ARMS = ('base','corrected','dialogue','both')
PRIMARY = 'both41'
PATHS = {f'{a}{s}':old_paths[f'b{s}_{s}'] if a=='base' else ROOT/a/str(s)
         for a in ARMS for s in SEEDS}


def validate_base():
    rows = base.checked()
    if old_grid()!=ev.read(base.DATA/'batch-grid.json'):
        raise ValueError('Control model or training records changed')
    return rows


def dataset(kind):
    rows=validate_base()
    if kind=='base':
        return rows
    lock=ev.read(DATA/'training-lock.json')
    updated=ev.read(DATA/'training.json')
    if digest(updated)!=lock['training'] or any(lab.sha(lab.ROOT/f)!=h for f,h in lock['sources'].items()):
        raise ValueError('Changed conversational supervision')
    for a,b in zip(rows,updated,strict=True):
        if a['id']!=b['id'] or a['target']['coverage']!=b['target']['coverage']:
            raise ValueError('Slot class or order changed')
    if sum(x!=y for x,y in zip(rows,updated,strict=True))!=144:
        raise ValueError('Wrong number of replacements')
    return updated


def settings():
    import mlx.optimizers as optim
    sig=inspect.signature(optim.Adam)
    default={k:sig.parameters[k].default for k in ('betas','eps','bias_correction')}
    if tuple(default['betas'])!=(.9,.999) or default['eps']!=1e-8 or default['bias_correction'] is not False:
        raise ValueError('Pinned Adam defaults changed')
    return default


def fit(model,tok,vocab,train,dev,cache,checks,seed,arm):
    import mlx.core as mx
    import mlx.nn as nn
    import mlx.optimizers as optim
    from mlx.utils import tree_flatten, tree_map
    from mlx_lm.tuner.utils import linear_to_lora_layers

    dest=PATHS[f'{arm}{seed}']
    dest.mkdir(parents=True)
    original=ev.read(PATHS[f'base{seed}']/'run.json')
    depth=CONFIG['depth']
    config=sweep.configuration(CONFIG)
    schedule=base.batches(train,seed)
    mx.random.seed(seed)
    model.freeze()
    linear_to_lora_layers(model,depth,config['lora_parameters'])
    weights=dict(tree_flatten(model.trainable_parameters()))
    if len(weights)!=2*depth*len(config['lora_parameters']['keys']) or any(
            not name.endswith(('.lora_a','.lora_b')) for name in weights):
        raise ValueError('Unexpected trainable parameters')
    h=hashlib.sha256()
    for name,tensor in sorted(weights.items()):
        h.update(name.encode())
        h.update(memoryview(tensor.astype(mx.float32)).tobytes())
    if h.hexdigest()!=original['initialization'] or digest(schedule)!=original['order']:
        raise ValueError('Unpaired initialization or permutation')
    args=settings() | dict(learning_rate=CONFIG['rate'],bias_correction=arm in ('corrected','both'))
    meta=dict(seed=seed,initialization=h.hexdigest(),order=digest(schedule),parity=checks,
              train=digest(train),dev=digest(dev),recipe=original['recipe'],batch=6,adam=args,
              source=lab.sha(Path(__file__)),protocol=lab.sha(DATA/'protocol.md'),
              optimizer_source=lab.sha(Path(inspect.getfile(optim.Adam))))
    sft.dump(dest/'run.json',meta)
    optimizer=optim.Adam(**args)
    grad=nn.value_and_grad(model,lambda net,*batch:sweep.objective(net,*batch,depth))
    model.train()
    mx.reset_peak_memory()
    start=monotonic()
    steps=[]
    norms=[]
    for group in schedule:
        total=None
        records=[]
        for key in group:
            hidden,pos,labels=cache[key]
            loss,grads=grad(model,hidden[depth],pos,labels)
            g=tree_map(lambda v:v.astype(mx.float32),grads)
            total=g if total is None else tree_map(lambda a,b:a+b,total,g)
            mx.eval(total,loss)
            if not math.isfinite(loss.item()):
                raise ValueError('Non-finite objective')
            records.append(dict(id=key,loss=loss.item(),tokens=labels.size))
        if not steps and args['bias_correction']:
            peer='base' if arm=='corrected' else 'dialogue'
            if records!=ev.read(PATHS[f'{peer}{seed}']/'trace.json')['steps'][0]:
                raise ValueError('Before-update objective differs between paired arms')
        average=tree_map(lambda a,b:(a/len(group)).astype(b.dtype),total,grads)
        before=dict(tree_flatten(model.trainable_parameters()))
        optimizer.update(model,average)
        mx.eval(model.trainable_parameters(),optimizer.state)
        diffs=[mx.square(v.astype(mx.float32)-before[k].astype(mx.float32)).sum()
               for k,v in tree_flatten(model.trainable_parameters())]
        norm=mx.sqrt(mx.stack(diffs).sum()).item()
        if not 0<norm<math.inf:
            raise ValueError('Invalid parameter step')
        norms.append(norm)
        steps.append(records)
        if len(steps)%8==0:
            print(arm,seed,len(steps),round(monotonic()-start,1),flush=True)
    file=dest/'adapters.safetensors'
    mx.save_safetensors(str(file),dict(tree_flatten(model.trainable_parameters())))
    sft.dump(dest/'adapter_config.json',config)
    sft.dump(dest/'trace.json',dict(steps=steps,update_norms=norms,elapsed=monotonic()-start,
             peak_bytes=mx.get_peak_memory(),parameters=sum(v.size for v in weights.values()),
             adapter=lab.sha(file),config=lab.sha(dest/'adapter_config.json')))
    evaluate(model,tok,vocab,dev,cache,depth,dest)


def train_grid(kind):
    import mlx.core as mx
    from mlx_lm import load
    from local_ai_qlora import grammar_tokenizer
    settings()
    train=dataset(kind)
    arms={'base':['corrected'],'dialogue':['dialogue','both']}[kind]
    dev=[r for r in examples() if r['split']=='dev']
    model,tok=sft.load(41)
    model.eval()
    vocab=grammar_tokenizer(tok._tokenizer,lab.MODEL,tok.eos_token_ids)
    encoded=[encode(tok,r) for r in train+dev]
    depths={CONFIG['depth']}
    cache=sweep.features(model,encoded,depths)
    checks=sweep.parity(model,encoded,cache,depths)
    del model
    gc.collect()
    mx.clear_cache()
    for seed in SEEDS:
        for arm in arms:
            dest=PATHS[f'{arm}{seed}']
            if (dest/'validation.json').exists():
                checkpoint(dest)
                continue
            model,_=load(str(lab.MODEL),tokenizer_config={'trust_remote_code':False,'local_files_only':True})
            fit(model,tok,vocab,train,dev,cache,checks,seed,arm)
            del model
            gc.collect()
            mx.clear_cache()


if __name__=='__main__':
    train_grid(sys.argv[1])
