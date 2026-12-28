"""Phase 5 crossed 16-layer QLoRA experiments. Offline research only."""
import argparse
import gc
import hashlib
import itertools
import json
import math
from pathlib import Path
import random
from time import monotonic

from parcel_sft import CACHE as OLD, DATA as PRIOR, ev, lab, sft, verify
from parcel_sft_grid import encode, evaluate, examples, sweep
from parcel_sft_model import checkpoint

ROOT = OLD.parent / 'parcel-sft16'
DATA = PRIOR.parent / 'parcel-sft16'
SEEDS = (41, 73, 109)
CELLS = tuple(itertools.product(SEEDS, repeat=2))
CONFIG = sweep.BASE | {'depth': 16}


def digest(obj):
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def order(rows, seed):
    return random.Random(seed).sample([r['id'] for r in rows], len(rows))


def fit(model, tok, vocab, train, dev, cache, init, shuffle, folder, meta):
    import mlx.core as mx
    import mlx.nn as nn
    import mlx.optimizers as optim
    from mlx.utils import tree_flatten
    from mlx_lm.tuner.utils import linear_to_lora_layers

    depth = CONFIG['depth']
    config = sweep.configuration(CONFIG)
    schedule = order(train, shuffle)
    mx.random.seed(init)
    model.freeze()
    linear_to_lora_layers(model, depth, config['lora_parameters'])
    params = dict(tree_flatten(model.trainable_parameters()))
    if len(params) != 2 * depth * len(config['lora_parameters']['keys']) or any(
            not name.endswith(('.lora_a', '.lora_b')) for name in params):
        raise ValueError('Non-adapter weights detected')
    # Hash logical tensor bytes, independent of safetensors serialization order.
    h = hashlib.sha256()
    for name, tensor in sorted(params.items()):
        h.update(name.encode())
        h.update(memoryview(tensor.astype(mx.float32)).tobytes())
    sft.dump(folder / 'run.json', dict(meta, init=init, shuffle=shuffle, initialization=h.hexdigest(),
                                      order=digest(schedule)))
    optimizer = optim.Adam(learning_rate=CONFIG['rate'])
    step = nn.value_and_grad(model, lambda net, *batch: sweep.objective(net, *batch, depth))
    trace = []
    mx.reset_peak_memory()
    start = monotonic()
    model.train()
    for key in schedule:
        states, pos, labels = cache[key]
        loss, grads = step(model, states[depth], pos, labels)
        optimizer.update(model, grads)
        mx.eval(model.trainable_parameters(), optimizer.state, loss)
        if not math.isfinite(loss.item()):
            raise ValueError('Non-finite objective')
        trace.append(dict(id=key, loss=loss.item(), tokens=labels.size))
        if len(trace) % 48 == 0:
            print(folder.name, len(trace), round(monotonic()-start,1), flush=True)
    weights = folder / 'adapters.safetensors'
    mx.save_safetensors(str(weights), dict(tree_flatten(model.trainable_parameters())))
    sft.dump(folder / 'adapter_config.json', config)
    sft.dump(folder / 'trace.json', dict(steps=trace, elapsed=monotonic()-start,
             peak_bytes=mx.get_peak_memory(), parameters=sum(p.size for p in params.values()),
             adapter=lab.sha(weights), config=lab.sha(folder / 'adapter_config.json')))
    evaluate(model,tok,vocab,dev,cache,depth,folder)


def train_grid(dataset):
    import mlx.core as mx
    from mlx_lm import load
    from local_ai_qlora import grammar_tokenizer
    baseline = verify()
    rows = examples()
    train = [r for r in rows if r['split']=='train']
    dev = [r for r in rows if r['split']=='dev']
    if dataset == 'expanded':
        train = ev.read(DATA/'training.json')
        if digest(train) != ev.read(DATA/'training-lock.json')['examples']:
            raise ValueError('Changed expanded data')
    if len({r['id'] for r in train+dev}) != len(train+dev):
        raise ValueError('Overlapping or repeated examples')
    model, tok = sft.load(41)
    model.eval()
    vocab = grammar_tokenizer(tok._tokenizer, lab.MODEL, tok.eos_token_ids)
    encoded = [encode(tok,r) for r in train+dev]
    depths = {CONFIG['depth']}
    cache = sweep.features(model, encoded, depths)
    checks = sweep.parity(model, encoded, cache, depths)
    del model
    gc.collect()
    mx.clear_cache()
    meta = dict(baseline=baseline, model=ev.lines(ev.STOCK)[0], parity=checks,
                training=digest(train), dev=digest(dev), source=lab.sha(Path(__file__)),
                protocol=lab.sha(DATA/'protocol.md'), recipe={k:v for k,v in CONFIG.items() if k!='seed'})
    for init, shuffle in CELLS:
        folder = ROOT / dataset / f'{init}-{shuffle}'
        if (folder/'validation.json').exists():
            checkpoint(folder)
            saved = ev.read(folder/'run.json')
            if any(saved[k]!=v for k,v in meta.items()):
                raise ValueError('Attempt to mix experiments')
            continue
        folder.mkdir(parents=True)
        model, _ = load(str(lab.MODEL), tokenizer_config={'trust_remote_code': False, 'local_files_only': True})
        fit(model,tok,vocab,train,dev,cache,init,shuffle,folder,meta)
        if dataset=='original' and init==shuffle==41:
            original = OLD/'grid/last16/pass-1'
            prior = ev.read(original/'trace.json')
            print('Original trace matches', prior['steps']==ev.read(folder/'trace.json')['steps'])
            actual, saved = [mx.load(str(p/'adapters.safetensors')) for p in (folder,original)]
            if actual.keys()!=saved.keys() or not all(mx.array_equal(v,saved[k]).item() for k,v in actual.items()):
                raise ValueError('Failed to reproduce the original adapter')
            print('Original tensors verified')
        del model
        gc.collect()
        mx.clear_cache()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('dataset', choices=('original','expanded'))
    train_grid(parser.parse_args().dataset)
