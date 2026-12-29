"""Paired, offline preference optimization of the verified 109 coverage adapter."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import random
from time import monotonic

import parcel5_baseline as baseline
from parcel_sft import lab, ev, sft
from parcel_sft_model import checkpoint

HERE = Path(__file__).resolve().parent
REPORT = lab.ROOT / 'docs/parcel-phase6'
WORK = lab.CACHE / REPORT.name
ARMS = ('dpo', 'simpo')
RECIPE = dict(seed=109, batch=6, micro=2, learning_rate=5e-6, bias_correction=True,
              dpo_beta=0.1, simpo_beta=2.0, simpo_margin=0.5)


def digest(obj):
    # In particular, JSON property order changes the teacher-forced tokens.
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, separators=(',', ':'),
                                     allow_nan=False).encode()).hexdigest()


def seal(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        sft.dump(path, obj)
    if digest(ev.read(path)) != digest(obj):
        raise ValueError(f'Changed locked artifact {path}')


def sources(files):
    return {str(p.relative_to(lab.ROOT)): lab.sha(p) for p in files}


def schedule(rows):
    keys = [r['id'] for r in rows]
    if len(set(keys)) != len(keys):
        raise ValueError('Duplicate training IDs')
    random.Random(RECIPE['seed']).shuffle(keys)
    return [keys[i:i+RECIPE['batch']] for i in range(0, len(keys), RECIPE['batch'])]


def freeze():
    import parcel6_pairs
    import parcel6_review

    control = baseline.adapter_paths()['coverage']
    pairs = parcel6_pairs.build()
    parcel6_review.verify(pairs)
    rows = [r for r in pairs if r['task'] == 'coverage']
    if not 500 <= len(rows) <= len(pairs) <= 1000:
        raise ValueError('Expected 500–1,000 reviewed pairs')
    seal(REPORT / 'pairs.json', pairs)
    files = [Path(__file__), HERE/'parcel6_review.py', *sorted(HERE.glob('parcel6_pairs*.py')),
             HERE/'parcel5_baseline.py', HERE/'ministral_conversation.py', HERE/'parcel-sft.sh',
             REPORT/'protocol.md', REPORT/'pair-review.md', REPORT/'pairs.json']
    lock = dict(tag=baseline.TAG, weights=checkpoint(control), pairs=digest(pairs),
                tasks=Counter(r['task'] for r in pairs), recipe=RECIPE, arms=list(ARMS),
                training=digest(rows), order=schedule(rows), sources=sources(files))
    seal(REPORT/'training-lock.json', lock)
    print('Sealed', lock['tasks'], lock['weights'], flush=True)


def verify():
    control = baseline.adapter_paths()['coverage']
    lock = ev.read(REPORT/'training-lock.json')
    if (lock['tag'] != baseline.TAG or lock['weights'] != checkpoint(control)
            or lock['recipe'] != RECIPE or lock['arms'] != list(ARMS)
            or any(lab.sha(lab.ROOT/name) != h for name, h in lock['sources'].items())):
        raise ValueError('Changed training inputs')
    pairs = ev.read(REPORT/'pairs.json')
    rows = [r for r in pairs if r['task'] == 'coverage']
    if digest(pairs) != lock['pairs'] or digest(rows) != lock['training'] or schedule(rows) != lock['order']:
        raise ValueError('Changed preference pairs or order')
    return control, rows


def encode(tok, row):
    """Construct both causal examples from one prompt. Return inputs and assistant spans."""
    pair = []
    for key in ('chosen', 'rejected'):
        text = json.dumps(row[key], separators=(',', ':'))
        ids, mask = lab.encode(tok, row['prompt'], [(row['user'], text)])
        start = mask.index(True)
        if not start or not all(mask[start:]) or ids[-1] not in tok.eos_token_ids:
            raise ValueError('Invalid completion mask')
        pair.append((ids, start))
    (a, i), (b, j) = pair
    if a[:i] != b[:j] or a == b:
        raise ValueError('Expected distinct completions with identical conditioning')
    return pair


def pack(examples):
    """Right padding is invisible to earlier causal positions. Gather only scored logits."""
    width = max(len(ids) - 1 for ids, _ in examples)
    length = max(len(ids) - i for ids, i in examples)
    tokens, positions, labels, mask = [], [], [], []
    for ids, start in examples:
        n = len(ids) - start
        tokens.append(ids[:-1] + [0] * (width - len(ids) + 1))
        positions.append(list(range(start - 1, len(ids) - 1)) + [0] * (length - n))
        labels.append(ids[start:] + [0] * (length - n))
        mask.append([True] * n + [False] * (length - n))
    return tokens, positions, labels, mask


def features(model, examples, depth):
    import mlx.core as mx
    from mlx_lm.models.base import create_attention_mask
    tokens, positions, labels, mask = map(mx.array, pack(examples))
    hidden = model.language_model.model.embed_tokens(tokens)
    causal = create_attention_mask(hidden)
    for layer in model.layers[:-depth]:
        hidden = layer(hidden, mask=causal)
    mx.eval(hidden, positions, labels, mask)
    return hidden, positions, labels, mask


def logps(model, batch, depth):
    import mlx.core as mx
    import mlx.nn as nn
    from mlx_lm.models.base import create_attention_mask
    hidden, pos, labels, mask = batch
    causal = create_attention_mask(hidden)
    for layer in model.layers[-depth:]:
        hidden = layer(hidden, mask=causal)
    scored = hidden[mx.arange(pos.shape[0])[:, None], pos]
    logits = model.language_model.lm_head(model.language_model.model.norm(scored))
    nll = nn.losses.cross_entropy(logits.astype(mx.float32), labels)
    return -mx.where(mask, nll, 0).sum(axis=1).reshape(-1, 2)


def margin(arm, scores, counts, reference):
    if arm == 'dpo':
        relative = scores - reference
        return RECIPE['dpo_beta'] * (relative[:, 0] - relative[:, 1])
    if arm == 'simpo':
        normalized = scores / counts
        return RECIPE['simpo_beta'] * (normalized[:, 0] - normalized[:, 1]) - RECIPE['simpo_margin']
    raise ValueError('Unknown preference method')


def objective(model, arm, batch, reference, depth):
    import mlx.core as mx
    scores = logps(model, batch, depth)
    counts = batch[-1].sum(axis=1).reshape(-1, 2)
    return mx.logaddexp(0., -margin(arm, scores, counts, reference)).mean()


def restore(model, control):
    import mlx.core as mx
    from mlx.utils import tree_flatten
    tensors = mx.load(str(control/'adapters.safetensors'))
    model.load_weights(list(tensors.items()), strict=False)
    current = dict(tree_flatten(model.trainable_parameters()))
    if (not current or current.keys() != tensors.keys()
            or any(not k.endswith(('.lora_a', '.lora_b')) or not mx.array_equal(v, tensors[k]).item()
                   for k, v in current.items())):
        raise ValueError('Trainable tensors differ from frozen 109')
    return current


def parity(model, examples, scores):
    import mlx.core as mx
    import mlx.nn as nn
    # Use identical batch geometry for the 4-bit matrix kernels. Independently
    # shift every target in the full sequence and slice away prompt and padding.
    x = mx.array(pack(examples)[0])
    full = model(x)
    errors = []
    for index, ((ids, start), score) in enumerate(zip(examples, scores.flatten().tolist(), strict=True)):
        logits = full[index, start-1:len(ids)-1].astype(mx.float32)
        nll = nn.losses.cross_entropy(logits, mx.array(ids[start:])).sum().item()
        errors.append(abs(score + nll))
    if any(not math.isfinite(e) or e > 0.01 for e in errors):
        raise ValueError(f'Cached and full sequence log probabilities differ {errors}')
    return errors


def prepare(model, tok, rows, depth):
    import mlx.core as mx
    encoded = {r['id']: encode(tok, r) for r in rows}
    checks, cached, reference = [], [], {}
    groups = schedule(rows)
    longest = max(encoded, key=lambda k: max(len(ids) for ids, _ in encoded[k]))
    for index, group in enumerate(groups, 1):
        parts = []
        for i in range(0, len(group), RECIPE['micro']):
            ids = group[i:i+RECIPE['micro']]
            examples = [item for k in ids for item in encoded[k]]
            batch = features(model, examples, depth)
            ref = mx.stop_gradient(logps(model, batch, depth))
            mx.eval(ref)
            if not mx.isfinite(ref).all().item():
                raise ValueError('Non-finite frozen reference')
            if not checks or longest in ids:
                checks.extend(parity(model, examples, ref))
            reference.update(zip(ids, ref.tolist(), strict=True))
            parts.append((batch, ref))
        cached.append(parts)
        if index % 10 == 0:
            print('Frozen 109 log probabilities', index, '/', len(groups), flush=True)
    return cached, checks, reference


def fit(model, control, arm, cached, depth, smoke=False):
    import mlx.core as mx
    import mlx.nn as nn
    import mlx.optimizers as optim
    from mlx.utils import tree_flatten, tree_map

    mx.random.seed(RECIPE['seed'])
    initial = restore(model, control)
    optimizer = optim.Adam(learning_rate=RECIPE['learning_rate'], bias_correction=RECIPE['bias_correction'])
    grad = nn.value_and_grad(model, lambda net, batch, ref: objective(net, arm, batch, ref, depth))
    model.train()
    start = monotonic()
    mx.reset_peak_memory()
    steps = []
    for index, parts in enumerate(cached, 1):
        total = None
        n = sum(ref.shape[0] for _, ref in parts)
        value = 0.
        for batch, ref in parts:
            loss, g = grad(model, batch, ref if arm == 'dpo' else None)
            factor = ref.shape[0] / n
            scaled = tree_map(lambda v: v.astype(mx.float32) * factor, g)
            total = scaled if total is None else tree_map(lambda a, b: a + b, total, scaled)
            mx.eval(total, loss)
            value += loss.item() * factor
        if not math.isfinite(value) or (index == 1 and arm == 'dpo' and abs(value - math.log(2)) > 1e-6):
            raise ValueError('Invalid objective or incorrect initial policy')
        before = dict(tree_flatten(model.trainable_parameters()))
        optimizer.update(model, tree_map(lambda v, p: v.astype(p.dtype), total, g))
        mx.eval(model.trainable_parameters(), optimizer.state)
        diffs = [mx.square(v.astype(mx.float32) - before[k].astype(mx.float32)).sum()
                 for k, v in tree_flatten(model.trainable_parameters())]
        norm = mx.sqrt(mx.stack(diffs).sum()).item()
        if not 0 < norm < math.inf:
            raise ValueError('Invalid adapter update')
        steps.append(dict(pairs=n, loss=value, update_norm=norm))
        if index % 5 == 0 or index == len(cached):
            print(arm, index, '/', len(cached), 'loss', round(value, 5),
                  'elapsed', round(monotonic()-start, 1), flush=True)
    if smoke:
        return steps
    dest = WORK / arm
    dest.mkdir()
    weights = dest/'adapters.safetensors'
    mx.save_safetensors(str(weights), dict(tree_flatten(model.trainable_parameters())))
    seal(dest/'adapter_config.json', ev.read(control/'adapter_config.json'))
    result = dict(method=arm, lock=lab.sha(REPORT/'training-lock.json'), initial=checkpoint(control),
                  adapter=lab.sha(weights), config=lab.sha(dest/'adapter_config.json'),
                  parameters=sum(p.size for p in initial.values()), elapsed=monotonic()-start,
                  peak_bytes=mx.get_peak_memory(), steps=steps)
    seal(dest/'trace.json', result)
    if checkpoint(dest) == result['initial']:
        raise ValueError('Unchanged adapter')
    return result


def train(smoke=False):
    import mlx.core as mx
    from mlx_lm.tuner.utils import load_adapters

    if smoke:
        control = baseline.adapter_paths()['coverage']
        rows = []
        for r in ev.read(REPORT.parent/'parcel-sft16-dialogue/training.json')[:8]:
            chosen = r['target']
            other = next(x for x in r['schema']['properties']['coverage']['enum'] if x != chosen['coverage'])
            rows.append(dict(r, chosen=chosen, rejected=dict(chosen, coverage=other)))
    else:
        control, rows = verify()
    depth = ev.read(control/'adapter_config.json')['num_layers']
    model, tok = sft.load(41)
    model.freeze()
    load_adapters(model, str(control))
    model.eval()
    restore(model, control)
    print('Verified 109 tensors. Preparing', len(rows), 'pairs.', flush=True)
    cached, checks, reference = prepare(model, tok, rows, depth)
    print('Full forward parity errors', checks, flush=True)
    if not smoke:
        seal(WORK/'reference.json', reference)
    runs = {}
    for arm in ARMS:
        path = WORK / arm
        if not smoke and (path/'trace.json').exists():
            trace = ev.read(path/'trace.json')
            if (trace['method'] != arm or trace['lock'] != lab.sha(REPORT/'training-lock.json')
                    or trace['initial'] != checkpoint(control) or trace['adapter'] != checkpoint(path)
                    or [s['pairs'] for s in trace['steps']] != list(map(len, schedule(rows)))):
                raise ValueError('Invalid existing run')
            runs[arm] = trace
        else:
            runs[arm] = fit(model, control, arm, cached, depth, smoke)
    if not smoke:
        verify()
        if len({r['adapter'] for r in runs.values()}) != len(ARMS):
            raise ValueError('Duplicate candidate weights')
        seal(REPORT/'training.json', dict(runs=runs, errors=checks, reference=digest(reference)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['freeze', 'verify', 'train', 'smoke'])
    action = parser.parse_args().action
    {'freeze': freeze, 'verify': verify, 'train': train, 'smoke': lambda: train(True)}[action]()
