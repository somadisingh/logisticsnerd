"""Supervised training of the 16-layer context and coverage adapter. Local MLX only."""
from collections import Counter
import gc
import hashlib
import inspect
import math
from pathlib import Path
from random import Random
from time import monotonic

from parcel5_context_data import WORK, REPORT, SEEDS, checked, base, digest, ev, lab, save, sft, trial
from parcel_dialogue_train import CONFIG, checkpoint, encode, evaluate, examples, settings, sweep

PATHS={f'joint{s}':WORK/'joint'/str(s) for s in SEEDS}
ADAM=dict(learning_rate=CONFIG['rate'],betas=[.9,.999],eps=1e-8,bias_correction=True)


def batches(rows,seed):
    """Preserve old coverage minibatches, interleave eight more, then add two relation tasks per step."""
    rng=Random(seed)
    previous=base.batches(rows[:288],seed)
    by_id={r['id']:r['target'] for r in rows}
    def stratum(field,values):
        ids=[r['id'] for r in rows[288:] if r['target'].get(field) in values]
        return rng.sample(ids,len(ids))
    yes=stratum('coverage',{'available'})
    no=stratum('coverage',{'missing data'})
    name=stratum('coverage',{'unknown name'})
    extra=[[a,b,*yes[4*i:4*i+4]] for i,(a,b) in enumerate(zip(no,name,strict=True))]
    locations=set(rng.sample(range(len(previous)+len(extra)),len(extra)))
    it,more=iter(previous),iter(extra)
    cont=stratum('relation',{'continuation'})
    other=stratum('relation',{'independent','ambiguous'})
    groups=[]
    for i,(a,b) in enumerate(zip(cont,other,strict=True)):
        group=next(more if i in locations else it)+[a,b]
        counts=Counter(by_id[k].get('coverage','relation') for k in group)
        if counts!={'available':4,'missing data':1,'unknown name':1,'relation':2}:
            raise ValueError('Unbalanced training update')
        groups.append(group)
    if len(groups)!=56 or sorted(key for g in groups for key in g)!=sorted(by_id) or len(rows)!=len(by_id):
        raise ValueError('Incomplete or duplicated training row')
    return groups


def fit(model,tok,vocab,train,dev,cache,parity,seed):
    import mlx.core as mx
    import mlx.nn as nn
    import mlx.optimizers as optim
    from mlx.utils import tree_flatten, tree_map
    from mlx_lm.tuner.utils import linear_to_lora_layers
    path=PATHS[f'joint{seed}']
    config=sweep.configuration(CONFIG)
    depth=CONFIG['depth']
    previous=ev.read(trial.PATHS[f'both{seed}']/'run.json')
    schedule=batches(train,seed)
    settings()
    mx.random.seed(seed)
    model.freeze()
    linear_to_lora_layers(model,depth,config['lora_parameters'])
    weights=dict(tree_flatten(model.trainable_parameters()))
    if len(weights)!=2*depth*len(config['lora_parameters']['keys']) or any(
            not n.endswith(('.lora_a','.lora_b')) for n in weights):
        raise ValueError('Unexpected trainable parameters')
    h=hashlib.sha256()
    for name,tensor in sorted(weights.items()):
        h.update(name.encode())
        h.update(memoryview(tensor.astype(mx.float32)).tobytes())
    source=lab.sha(Path(inspect.getfile(optim.Adam)))
    if (h.hexdigest()!=previous['initialization'] or previous['adam']!=ADAM or
            source!=previous['optimizer_source']):
        raise ValueError('Changed initialization or Adam')
    path.mkdir(parents=True)
    save(path/'run.json',dict(seed=seed,train=digest(train),dev=digest(dev),order=digest(schedule),
         parity=parity,initialization=h.hexdigest(),optimizer_source=source,adam=ADAM,
         source=lab.sha(Path(__file__)),lock=lab.sha(REPORT/'training-lock.json'),batch=8))
    optimizer=optim.Adam(**ADAM)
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
            floats=tree_map(lambda v:v.astype(mx.float32),grads)
            total=floats if total is None else tree_map(lambda a,b:a+b,total,floats)
            mx.eval(total,loss)
            if not math.isfinite(loss.item()):
                raise ValueError('Invalid objective')
            records.append(dict(id=key,loss=loss.item(),tokens=labels.size))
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
            print('joint',seed,len(steps),round(monotonic()-start,1),flush=True)
    file=path/'adapters.safetensors'
    mx.save_safetensors(str(file),dict(tree_flatten(model.trainable_parameters())))
    save(path/'adapter_config.json',config)
    save(path/'trace.json',dict(steps=steps,update_norms=norms,elapsed=monotonic()-start,
          peak_bytes=mx.get_peak_memory(),parameters=sum(v.size for v in weights.values()),
          adapter=lab.sha(file),config=lab.sha(path/'adapter_config.json')))
    evaluate(model,tok,vocab,dev,cache,depth,path)


def grid():
    train=checked()
    dev=[r for r in examples() if r['split']=='dev']
    out={}
    for seed in SEEDS:
        mode=f'joint{seed}'
        path=PATHS[mode]
        prev=ev.read(trial.PATHS[f'both{seed}']/'run.json')
        run=ev.read(path/'run.json')
        trace=ev.read(path/'trace.json')
        valid=ev.read(path/'validation.json')
        groups=batches(train,seed)
        if (run['seed']!=seed or run['train']!=digest(train) or run['dev']!=digest(dev) or
            run['lock']!=lab.sha(REPORT/'training-lock.json') or run['source']!=lab.sha(Path(__file__)) or
            run['order']!=digest(groups) or run['initialization']!=prev['initialization'] or
            run['optimizer_source']!=prev['optimizer_source'] or run['adam']!=ADAM or
            ev.read(path/'adapter_config.json')!=ev.read(trial.PATHS[f'both{seed}']/'adapter_config.json') or
            [[r['id'] for r in group] for group in trace['steps']]!=groups or
            len(trace['update_norms'])!=len(groups) or not all(0<n<math.inf for n in trace['update_norms']) or
            any(r['id']!=d['id'] or r['ok']!=(r['answer']==d['target']) for r,d in zip(valid,dev,strict=True))):
            raise ValueError('Unverified checkpoint '+mode)
        out[mode]=dict(run=run,trace=trace,weights=checkpoint(path),validation=valid,
                       dev_passed=sum(v['ok'] for v in valid))
    if len({v['weights'] for v in out.values()})!=len(SEEDS):
        raise ValueError('Repeated weights')
    return out


def train_grid():
    import mlx.core as mx
    from mlx_lm import load
    from local_ai_qlora import grammar_tokenizer
    rows=checked()
    dev=[r for r in examples() if r['split']=='dev']
    if len({r['id'] for r in rows+dev})!=len(rows)+len(dev):
        raise ValueError('Duplicate key')
    model,tok=sft.load(41)
    model.eval()
    vocab=grammar_tokenizer(tok._tokenizer,lab.MODEL,tok.eos_token_ids)
    encoded=[encode(tok,r) for r in rows+dev]
    depths={CONFIG['depth']}
    cache=sweep.features(model,encoded,depths)
    parity=sweep.parity(model,encoded,cache,depths)
    parity.update(sweep.parity(model,encoded[336:len(rows)],cache,depths))
    del model
    gc.collect()
    mx.clear_cache()
    for seed in SEEDS:
        path=PATHS[f'joint{seed}']
        if (path/'validation.json').exists():
            checkpoint(path)
            continue
        model,_=load(str(lab.MODEL),tokenizer_config={'trust_remote_code':False,'local_files_only':True})
        fit(model,tok,vocab,rows,dev,cache,parity,seed)
        del model
        gc.collect()
        mx.clear_cache()
    save(REPORT/'grid.json',grid())


if __name__=='__main__':
    train_grid()
