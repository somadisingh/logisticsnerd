"""Offline Phase 6.1. Contrast missing requests, their two continuations and complete requests."""
import argparse
from contextlib import redirect_stdout
import gc
from io import StringIO
import math
from pathlib import Path
import random
import re
from time import perf_counter

import ministral_phase61_refine as prior

lab, ev, sft = prior.lab, prior.ev, prior.sft
study = prior.first.study
ROOT = prior.ROOT.parent / 'targeted'
PREVIOUS = prior.ROOT / 'results.json'
BASE = lab.CACHE / 'phase61-refine-01/48/pass-1'
CONFIG = study.configuration(study.BASE)


def complete(row):
    return row['q'] + ' ' + row['branches'][row['complete']][0]


def inputs():
    _, dev, legacy, paired = prior.audit()
    if ev.read(PREVIOUS)['run'] != prior.manifest():
        raise ValueError('Previous run changed')
    train, transfer = [ev.lines(ROOT / (name + '.jsonl')) for name in ('train', 'transfer')]
    if len(train) != 24 or len(transfer) != 12 or len({r['id'] for r in train+transfer}) != 36:
        raise ValueError('Case count or ID mismatch')
    for r in train + transfer:
        if (len(r['branches']) != 2 or r['complete'] not in (0, 1) or not r['ask'].endswith('?')
                or any(len(set(col)) != 2 or not all(col) for col in zip(*r['branches'], strict=True))):
            raise ValueError('Invalid contrast ' + r['id'])
    prior_q = list(sft.pool.seed.protected())
    for base in (sft.pool.seed.ROOT, sft.pool.ROOT):
        for path in base.glob('*.jsonl'):
            prior_q.extend(q for rec in ev.lines(path) for q, _ in rec['turns'])
    for suite in (dev, legacy, paired):
        prior_q.extend(q for group in suite.values() for turns in group.values() for q, *_ in turns)
    # Mask digits when screening openings. Short fragments like "12 kg" are meaningful only in context.
    splits = {}
    for name, cases in [('train', train), ('transfer', transfer)]:
        splits[name] = {'cases': {r['id']: [(r['q'], r['ask']), (complete(r), 'answer')] +
                                 [(r['q'] + ' ' + reply, a) for reply, a in r['branches']] for r in cases}}
    ev.check_splits(splits, prior_q)
    groups = {}
    for row in train:
        group = row['id']
        groups[group+'-ask'] = [[(row['q'], row['ask']), (reply, a)] for reply, a in row['branches']]
        groups[group+'-known'] = [[(complete(row), row['branches'][row['complete']][1])]]
    return groups, transfer, dev, legacy, paired


def manifest():
    files = [ROOT / f for f in ('train.jsonl', 'transfer.jsonl', 'protocol.md')]
    files += [PREVIOUS, prior.ROOT / 'review.json', prior.first.ROOT / 'review.json', Path(__file__)]
    return dict(files={str(p.relative_to(lab.ROOT)): lab.sha(p) for p in files},
                settings=study.BASE, model=ev.lines(ev.STOCK)[0])


def train(folder, groups):
    import mlx.core as mx
    import mlx.nn as nn
    import mlx.optimizers as optim
    from mlx.utils import tree_flatten, tree_map
    from mlx_lm.tuner.utils import linear_to_lora_layers
    model, tok = sft.load(41)
    model.eval()
    encoded = [(f'{key}.{i}', *lab.encode(tok, sft.SYSTEM, turns))
               for key, batch in groups.items() for i, turns in enumerate(batch)]
    cache = study.features(model, encoded, {8})
    checks = study.parity(model, encoded, cache, {8})
    print('Loss parity', checks, flush=True)
    mx.random.seed(41)
    model.freeze()
    linear_to_lora_layers(model, 8, CONFIG['lora_parameters'])
    weights = dict(tree_flatten(model.trainable_parameters()))
    if len(weights) != 48 or any(not k.endswith(('.lora_a', '.lora_b')) for k in weights):
        raise ValueError('Unexpected weights')
    optimizer = optim.Adam(learning_rate=study.BASE['rate'])
    step = nn.value_and_grad(model, lambda net, *args: study.objective(net, *args, 8))
    trace = []
    model.train()
    mx.reset_peak_memory()
    start = perf_counter()
    for key in random.Random(41).sample(list(groups), 48):
        grads = None
        losses, counts = [], []
        n = len(groups[key])
        for i in range(n):
            states, positions, labels = cache[f'{key}.{i}']
            value, g = step(model, states[8], positions, labels)
            mx.eval(value, g)
            if not math.isfinite(value.item()):
                raise ValueError('Nonfinite objective')
            losses.append(value.item())
            counts.append(labels.size)
            grads = g if grads is None else tree_map(lambda a, b: (a + b) * .5, grads, g)
        optimizer.update(model, grads)
        mx.eval(model.trainable_parameters(), optimizer.state)
        trace.append(dict(id=key, epoch=1, tokens=sum(counts), lengths=counts,
                          loss=sum(losses)/n, branches=losses))
        if len(trace) % 12 == 0:
            print('Steps', len(trace), 'loss', trace[-1]['loss'], flush=True)
    path = folder / 'specialist'
    path.mkdir()
    mx.save_safetensors(str(path/'adapters.safetensors'), dict(tree_flatten(model.trainable_parameters())))
    sft.dump(path/'adapter_config.json', CONFIG)
    sft.dump(path/'trace.json', dict(steps=trace, parameters=sum(v.size for v in weights.values()),
             parity=checks, elapsed=round(perf_counter()-start, 2), peak_bytes=mx.get_peak_memory(),
             adapter=lab.sha(path/'adapters.safetensors'), config=lab.sha(path/'adapter_config.json')))


def predict(model, tok, history):
    from mlx_lm import stream_generate
    from mlx_lm.sample_utils import make_sampler
    ids = lab.prompt(tok, history)
    text = []
    for res in stream_generate(model, tok, ids, max_tokens=lab.BUDGET, sampler=make_sampler(temp=0.)):
        text.append(res.text)
    return dict(answer=''.join(text), stop=res.finish_reason, tokens=res.generation_tokens)


def flows(model, tok, cases, folder, name):
    out = {}
    for case in cases:
        history = [lab.message('system', sft.SYSTEM), lab.message('user', case['q'])]
        opening = predict(model, tok, history)
        history.append(lab.message('assistant', opening['answer']))
        branches = [predict(model, tok, history + [lab.message('user', reply)])
                    for reply, _ in case['branches']]
        direct = predict(model, tok, [history[0], lab.message('user', complete(case))])
        out[case['id']] = dict(opening=opening, branches=branches, direct=direct)
        print(name, case['id'], 'completed', flush=True)
    sft.dump(folder / f'{name}-flows.json', out)


def evaluate(folder, name, inputs):
    from mlx_lm.tuner.utils import load_adapters
    _, cases, dev, legacy, pairs = inputs
    path = BASE if name == 'baseline' else folder / 'specialist'
    trace = ev.read(PREVIOUS)['models']['refined']['trace'] if name == 'baseline' else ev.read(path/'trace.json')
    if lab.sha(path/'adapters.safetensors') != trace['adapter'] or lab.sha(path/'adapter_config.json') != trace['config']:
        raise ValueError('Checkpoint mismatch')
    model, tok = sft.load(41)
    model = load_adapters(model, str(path))
    model.eval()
    if name == 'specialist':
        sft.measure(model, tok, legacy, folder/'legacy.json')
        for arm, group in (dev | pairs).items():
            suite = {arm: {k: [[q, a, []] for q, a in turns] for k, turns in group.items()}}
            raw = folder / f'{arm}-raw.json'
            with redirect_stdout(StringIO()):
                sft.measure(model, tok, suite, raw)
            rows = ev.read(raw)
            for r in rows:
                del r['ok']
            sft.dump(folder / f'{arm}.json', rows)
            print(arm, len(rows), 'replies', flush=True)
    flows(model, tok, cases, folder, name)


def activates(baseline, candidate, mode):
    """First reply only. If activated, use the specialist for this exchange and its follow-up."""
    text = candidate['answer'].strip()
    if candidate['stop'] != 'stop' or not text.endswith('?') or text.count('?') != 1 or len(text.split()) > 25:
        return False
    if mode == 'question':
        return True
    if mode != 'guarded':
        raise ValueError(mode)
    old = baseline['answer'].strip()
    return bool(re.match(r'^(?:check|verify|confirm|look up|find out|ask|compare|review)\b', old, re.I)
                and '?' not in old)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory', type=Path)
    p.add_argument('actions', nargs='+', choices=('train', 'specialist', 'baseline'))
    args = p.parse_args()
    folder = args.directory.resolve()
    if not folder.is_relative_to(lab.CACHE.resolve()):
        p.error('Use the local research cache')
    inputs_data = inputs()
    folder.mkdir(parents=True, exist_ok=True)
    if not (folder/'run.json').exists():
        sft.dump(folder/'run.json', manifest())
    if ev.read(folder/'run.json') != manifest():
        raise ValueError('Run changed')
    for action in args.actions:
        print('Starting', action, flush=True)
        if action == 'train':
            train(folder, inputs_data[0])
        else:
            evaluate(folder, action, inputs_data)
        gc.collect()
        import mlx.core as mx
        mx.clear_cache()


if __name__ == '__main__':
    main()
