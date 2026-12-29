"""Post hoc LoRA interpolation. No optimization, model selection or application changes."""
from collections import defaultdict
from os.path import commonprefix
from time import monotonic

from parcel6_train import (ARMS, REPORT, WORK, checkpoint, digest, encode, ev, lab, margin,
                           pack, seal, sft, verify)


def fixed_pairs(training):
    # Stratify by direction for availability. Also sample rank and status.
    strata = defaultdict(list)
    for r in training:
        field = r['contrast']
        key = (r['chosen'][field], r['rejected'][field]) if field == 'coverage' else (field,)
        strata[key].append(r)
    return [r for k in sorted(strata) for r in sorted(strata[k], key=lambda x: digest(x['id']))[:4]]


def encode_call(tok, row, choices):
    """Only score the first position at which the three legal answers differ."""
    alternatives = []
    for label in choices:
        answer = '{"coverage":"' + label + '","status":"all","rank":"none"}'
        ids, _ = lab.encode(tok, row['prompt'], [(row['user'], answer)])
        alternatives.append(ids)
    prefix = commonprefix(alternatives)
    options = [x[len(prefix)] for x in alternatives]
    if len(set(options)) != len(options):
        raise ValueError('Non-unique choice tokens')
    return (prefix + [options[0]], len(prefix)), options


def block(model, layers, hidden, prefix=None):
    import mlx.core as mx
    from mlx_lm.models.cache import KVCache
    from mlx_lm.models.base import create_attention_mask

    states = []
    for index, layer in enumerate(layers):
        cache = KVCache()
        if prefix is not None:
            k, v = prefix[index]
            cache.state = (mx.repeat(k, hidden.shape[0], axis=0),
                           mx.repeat(v, hidden.shape[0], axis=0), k.shape[2])
        hidden = layer(hidden, mask=create_attention_mask(hidden, cache=cache), cache=cache)
        if prefix is None:
            states.append(cache.keys_and_values())
    mx.eval(hidden, states)
    return hidden, states


def scan(names=False):
    import mlx.core as mx
    import mlx.nn as nn
    from mlx_lm.tuner.utils import load_adapters

    started = monotonic()
    control, rows = verify()
    inputs = ev.read(WORK/'probe-inputs.json')
    samples = inputs['samples']
    training = ev.read(REPORT/'training.json')
    original = mx.load(str(control/'adapters.safetensors'))
    depth = ev.read(control/'adapter_config.json')['num_layers']
    model, tok = sft.load(41)
    model.freeze()
    load_adapters(model, str(control))
    model.eval()
    base, upper = model.layers[:-depth], model.layers[-depth:]
    pairs = fixed_pairs(rows)
    if names:
        # Audit BOTH directions of every name contrast, independent of its measured loss.
        pairs = [r for r in rows if r['contrast'] == 'coverage' and
                 'unknown name' in (r['chosen']['coverage'], r['rejected']['coverage'])]
        samples = []
    choices = rows[0]['schema']['properties']['coverage']['enum']
    examples = [x for r in pairs for x in encode(tok, r)]
    calls, options = zip(*(encode_call(tok, r, choices) for r in samples)) if samples else ([], [])
    if samples and len(set(map(tuple, options))) != 1:
        raise ValueError('Inconsistent label encodings')
    shared = commonprefix([x[0] for x in examples + list(calls)])
    embed = model.language_model.model.embed_tokens
    shared_lower, lower_cache = block(model, base, embed(mx.array([shared])))
    print('Shared prefix', len(shared), 'tokens. Fixed training pairs', len(pairs), 'calls', len(calls))
    def chunks(data):
        for i in range(0, len(data), 8):
            section = [(ids[len(shared):], start-len(shared)) for ids, start in data[i:i+8]]
            tokens, positions, labels, mask = map(mx.array, pack(section))
            lower, _ = block(model, base, embed(tokens), lower_cache)
            yield lower, positions, labels, mask
    train = list(chunks(examples))
    test = list(chunks(calls))
    counts = mx.concatenate([b[-1].sum(axis=1) for b in train]).reshape(-1, 2)
    expected = mx.array([choices.index(r['expected']) for r in samples])
    reference = None
    paths = {}
    def score(chunks, coverage):
        scores = []
        for lower, pos, labels, mask in chunks:
            hidden, _ = block(model, upper, lower, upper_cache)
            selected = hidden[mx.arange(pos.shape[0])[:, None], pos]
            logits = model.language_model.lm_head(model.language_model.model.norm(selected)).astype(mx.float32)
            if coverage:
                value = logits[:, 0, :][:, mx.array(options[0])]
            else:
                value = -mx.where(mask, nn.losses.cross_entropy(logits, labels), 0.).sum(axis=1)
            mx.eval(value)
            scores.append(value)
        return mx.concatenate(scores)

    for arm in ARMS:
        if checkpoint(WORK/arm) != training['runs'][arm]['adapter']:
            raise ValueError('Endpoint changed')
        target = mx.load(str(WORK/arm/'adapters.safetensors'))
        path = []
        for alpha in ((0., 1.) if names else (0., .25, .5, .75, 1.)):
            if alpha == 0 and paths:
                path.append(next(iter(paths.values()))[0])
                continue
            weights = {k: (1-alpha)*v + alpha*target[k] for k, v in original.items()}
            model.load_weights(list(weights.items()), strict=False)
            _, upper_cache = block(model, upper, shared_lower)
            likelihood = score(train, False).reshape(-1, 2)
            if reference is None:
                reference = likelihood
            losses = {m: mx.logaddexp(0., -margin(m, likelihood, counts, reference)).mean().item()
                      for m in ARMS}
            if names:
                path.append(dict(alpha=alpha, losses=losses, training_logps=likelihood.tolist()))
                print(arm, alpha, losses, round(monotonic()-started, 1), flush=True)
                continue
            logits = score(test, True)
            predicted = mx.argmax(logits, axis=1)
            p = dict(alpha=alpha, losses=losses, correct=(predicted == expected).sum().item(),
                     coverage_nll=nn.losses.cross_entropy(logits, expected).mean().item(),
                     choice_logits=logits.tolist(), training_logps=likelihood.tolist(),
                     choices=[choices[i] for i in predicted.tolist()])
            path.append(p)
            print(arm, alpha, losses, p['correct'], p['coverage_nll'], round(monotonic()-started, 1), flush=True)
        paths[arm] = path
    if names:
        seal(REPORT/'name-audit.json', dict(lock=lab.sha(REPORT/'training-lock.json'),
             rows=[r['id'] for r in pairs], tokens=counts.tolist(), paths=paths))
        return
    seal(REPORT/'landscape.json', dict(source=digest(inputs), lock=lab.sha(REPORT/'evaluation-lock.json'),
         rows=[r['id'] for r in pairs], choices=choices, tokens=counts.tolist(),
         probes=[{k:v for k,v in row.items() if k not in ('prompt','user')} for row in samples],
         exclusions=inputs['counts'], paths=paths))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--names', action='store_true')
    scan(parser.parse_args().names)
