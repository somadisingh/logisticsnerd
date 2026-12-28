"""Supplementary, development-motivated Phase 5 experiment. No serving imports here."""
from collections import Counter
import gc
import hashlib
import json
import math
from pathlib import Path
from random import Random
import subprocess
import sys
from time import monotonic

from parcel16_data import (Access, BENCH, CASES, HERE, MATERIALIZER, Selection, THROUGH, catalog,
                           describe, history, offer, overlap, resolve)
from parcel16_eval import check_lock
from parcel16_train import (CONFIG, DATA, ROOT, SEEDS, checkpoint, digest, encode, evaluate, ev,
                            examples, lab, sft, sweep)


def supplement():
    requests = []
    for part in ('operations','metrics'):
        for family,rows in ev.read(DATA/(part+'.json')).items():
            for idx, row in enumerate(rows):
                key = f'{family}-{idx}'
                q,span,label,status,rank,names = row
                if not family.startswith(part+'-') or label!='available' or names:
                    raise ValueError('Unexpected supplemental label '+key)
                prior = None
                entries = catalog()
                if family=='metrics-edits':
                    start = offer('Count deliveries by carrier.',entries,Access(),THROUGH)
                    prior = resolve(start,Selection(measure='count_deliveries',group_by='carrier',
                                    status='all',rank='none',calendar='default'),THROUGH,Access())
                spec = offer(q,entries,Access(),THROUGH,prior)
                if spec.unbound or set(spec.bindings).intersection(sum(entries.values(),[])) or len(
                        spec.schema()['anyOf'])<=1:
                    raise ValueError('Conflicting literal '+key)
                outcomes = spec.outcomes()
                valid = {m for v in spec.variants() if 'status' in v['properties']
                         for m in v['properties']['measure']['enum']}
                output = ('continue previous request' if prior else
                          next((u for u,v in outcomes.items() if valid.intersection(v)),next(iter(outcomes))))
                context = dict(input=spec.message(q,describe(prior)),schema=spec.schema(),outcomes=outcomes)
                requests.append(dict(id=key,offer=context,inspect=span,output=output,amend=bool(prior),
                        target=dict(coverage=label,status=status,rank=rank)))
    return json.loads(subprocess.check_output(['node',MATERIALIZER],input=json.dumps(requests).encode()))


def batches(rows,seed):
    """Shuffle strata independently and retain matched catalog contexts in one update."""
    by_id = {r['id']:r for r in rows}
    rng = Random(seed)
    def shuffle(ids):
        return rng.sample(ids,len(ids))
    pairs = shuffle([k for k in by_id if k.endswith('-full')])
    others = [shuffle([k for k,r in by_id.items() if k.startswith(('freight-','carrier-'))
                       and r['target']['coverage']==label]) for label in ('available','missing data')]
    extra = [shuffle([k for k in by_id if k.startswith(prefix+'-')]) for prefix in ('operations','metrics')]
    groups = [[first, first.removesuffix('-full')+'-partial', *rest]
              for first,*rest in zip(pairs,*others,*extra,strict=True)]
    if len(groups)!=48 or sorted(k for g in groups for k in g)!=sorted(r['id'] for r in rows):
        raise ValueError('Not a partition of training inputs')
    return groups


def freeze(write=False):
    check_lock()
    base = ev.read(DATA/'training.json')
    more = supplement()
    train = base + more
    q = {r['id']:json.loads(r['user'])['question'] for r in more}
    if len(set(q.values()))!=len(more) or len({r['user'] for r in train})!=len(train):
        raise ValueError('Repeated supplemental utterance')
    prior = history()+[json.loads(r['user'])['question'] for r in base]
    fresh = {f"{c['id']}.{i}":u for c in BENCH['generated'](CASES.name) for i,u in enumerate(c['turns'])}
    files = [Path(__file__),DATA/'batch-protocol.md',DATA/'evaluation-lock.json',HERE/'parcel16_batch_eval.py',
             *[DATA/(p+ext) for p in ('operations','metrics') for ext in ('.json','.md')]]
    lock = dict(training=digest(train),max_supplement_prior=overlap(q,prior),
                max_fresh_supplement=overlap(fresh,q.values()),
                counts=Counter(r['target']['coverage'] for r in train),
                orders={str(i):digest(batches(train,i)) for i in SEEDS},
                sources={str(p.relative_to(lab.ROOT)):lab.sha(p) for p in files})
    if write:
        sft.dump(DATA/'batch-training.json',train)
        sft.dump(DATA/'batch-lock.json',lock)
    print(lock)


def checked():
    check_lock()
    lock = ev.read(DATA/'batch-lock.json')
    rows = ev.read(DATA/'batch-training.json')
    if digest(rows)!=lock['training'] or any(lab.sha(lab.ROOT/p)!=h for p,h in lock['sources'].items()):
        raise ValueError('Changed secondary trial')
    return rows


def fit(model,tok,vocab,train,dev,cache,checks,seed,dest):
    import mlx.core as mx
    import mlx.nn as nn
    import mlx.optimizers as optim
    from mlx.utils import tree_flatten, tree_map
    from mlx_lm.tuner.utils import linear_to_lora_layers
    depth = CONFIG['depth']
    config = sweep.configuration(CONFIG)
    schedule = batches(train,seed)
    mx.random.seed(seed)
    model.freeze()
    linear_to_lora_layers(model,depth,config['lora_parameters'])
    weights = dict(tree_flatten(model.trainable_parameters()))
    if len(weights)!=2*depth*len(config['lora_parameters']['keys']) or any(
            not name.endswith(('.lora_a','.lora_b')) for name in weights):
        raise ValueError('Unexpected trainable parameters')
    h = hashlib.sha256()
    for name,tensor in sorted(weights.items()):
        h.update(name.encode())
        h.update(memoryview(tensor.astype(mx.float32)).tobytes())
    original = ev.read(ROOT/'original'/f'{seed}-{seed}'/'run.json')
    if original['initialization']!=h.hexdigest() or ev.read(DATA/'batch-lock.json')['orders'][str(seed)]!=digest(schedule):
        raise ValueError('Unmatched startup or batch order')
    sft.dump(dest/'run.json',dict(seed=seed,initialization=h.hexdigest(),order=digest(schedule),parity=checks,
                                train=digest(train),dev=digest(dev),recipe=original['recipe'],batch=6))
    optimizer = optim.Adam(learning_rate=CONFIG['rate'])
    grad = nn.value_and_grad(model,lambda net,*batch:sweep.objective(net,*batch,depth))
    model.train()
    mx.reset_peak_memory()
    start = monotonic()
    steps = []
    for group in schedule:
        total = None
        records = []
        for key in group:
            hidden,pos,labels = cache[key]
            loss,grads = grad(model,hidden[depth],pos,labels)
            # Each example has equal weight, independent of answer length.
            g = tree_map(lambda v:v.astype(mx.float32),grads)
            total = g if total is None else tree_map(lambda a,b:a+b,total,g)
            mx.eval(total,loss)
            if not math.isfinite(loss.item()):
                raise ValueError('Non-finite objective')
            records.append(dict(id=key,loss=loss.item(),tokens=labels.size))
        average = tree_map(lambda a,b:(a/len(group)).astype(b.dtype),total,grads)
        optimizer.update(model,average)
        mx.eval(model.trainable_parameters(),optimizer.state)
        steps.append(records)
        if len(steps)%8==0:
            print(seed,len(steps),round(monotonic()-start,1),flush=True)
    file = dest/'adapters.safetensors'
    mx.save_safetensors(str(file),dict(tree_flatten(model.trainable_parameters())))
    sft.dump(dest/'adapter_config.json',config)
    sft.dump(dest/'trace.json',dict(steps=steps,elapsed=monotonic()-start,peak_bytes=mx.get_peak_memory(),
             parameters=sum(v.size for v in weights.values()),adapter=lab.sha(file),
             config=lab.sha(dest/'adapter_config.json')))
    evaluate(model,tok,vocab,dev,cache,depth,dest)


def run():
    import mlx.core as mx
    from mlx_lm import load
    from local_ai_qlora import grammar_tokenizer
    train = checked()
    dev = [r for r in examples() if r['split']=='dev']
    model,tok = sft.load(41)
    model.eval()
    vocab = grammar_tokenizer(tok._tokenizer,lab.MODEL,tok.eos_token_ids)
    encoded = [encode(tok,r) for r in train+dev]
    depths = {CONFIG['depth']}
    cache = sweep.features(model,encoded,depths)
    checks = sweep.parity(model,encoded,cache,depths)
    del model
    gc.collect()
    mx.clear_cache()
    for seed in SEEDS:
        dest = ROOT/'batch'/str(seed)
        if (dest/'validation.json').exists():
            checkpoint(dest)
            continue
        dest.mkdir(parents=True)
        model,_ = load(str(lab.MODEL),tokenizer_config={'trust_remote_code':False,'local_files_only':True})
        fit(model,tok,vocab,train,dev,cache,checks,seed,dest)
        del model
        gc.collect()
        mx.clear_cache()


if __name__=='__main__':
    if sys.argv[1]=='train':
        run()
    else:
        freeze(sys.argv[1]=='lock')
