"""Frozen model activations and grammar-level diagnostics with no application labels."""
import json
from os.path import commonprefix
import sys
from time import monotonic

import mlx.core as mx
import numpy as np

from parcel6_landscape import block
from p6r_common import checked, WORK, REPORT, CANDIDATES, lab, seal, sft, ev, digest
from p6r_head import label_prefix, project


def extract(model, tok, data):
    options = data['options']
    branch, ids = label_prefix(tok, data['prompt'], data['users'][0], options)
    full = [lab.prompt(tok, [lab.message('system', data['prompt']), lab.message('user', user)]) + branch
            for user in data['users']]
    shared = commonprefix(full)
    if any(len(x) == len(shared) for x in full):
        raise ValueError('No unique suffix')
    net = model.language_model
    embed = net.model.embed_tokens
    _, prefix = block(model, model.layers, embed(mx.array([shared])))
    hidden, base = [], []
    for i in range(0, len(full), 8):
        chunk = [x[len(shared):] for x in full[i:i+8]]
        width = max(map(len, chunk))
        tokens = mx.array([x+[0]*(width-len(x)) for x in chunk])
        lower, _ = block(model, model.layers, embed(tokens), prefix)
        h = net.model.norm(lower[mx.arange(len(chunk)), mx.array([len(x)-1 for x in chunk])])
        logits = net.lm_head(h)[:, mx.array(ids)]
        hidden.append(np.array(h.astype(mx.float32)))
        base.append(np.array(logits.astype(mx.float32)))
        if i % 80 == 0:
            print('Extracted', i+len(chunk), '/', len(full), flush=True)
    base = np.concatenate(base)
    samples = np.linspace(0, len(full)-1, min(len(full), 12), dtype=int)
    exact = np.stack([np.array(model(mx.array([full[i]]))[0,-1,mx.array(ids)].astype(mx.float32))
                      for i in samples])
    diff = np.abs(exact - base[samples])
    checks = dict(uncached=len(samples), same_top=int((exact.argmax(1)==base[samples].argmax(1)).sum()),
                  max_abs=float(diff.max()), mean_abs=float(diff.mean()), shared_tokens=len(shared),
                  prefix=branch, tokens=ids)
    print(checks)
    if not np.isfinite(diff).all() or checks['same_top'] < .80*len(samples) or checks['max_abs'] > 2:
        raise ValueError('Inspect cached vs uncached logits')
    return dict(hidden=np.concatenate(hidden), base=base, tokens=np.array(ids, dtype=np.int32)), checks


def decode(model, tok, data, idx, states):
    import guide_mlx as g
    vocab = g.grammar_tokenizer(tok._tokenizer, lab.MODEL, tok.eos_token_ids)
    grammar = g.LLMatcher.grammar_from_json_schema(data['schema'])
    net = model.language_model
    original = net.lm_head
    out = {}
    try:
        for mode, state in states.items():
            net.lm_head = original if state is None else project(original, state)
            answers = []
            for i in idx:
                inputs = [lab.message('system', data['prompt']), lab.message('user', data['users'][i])]
                generated = list(g.stream_generate(model, tok, g.generation_prompt(tok, inputs),
                      max_tokens=96, sampler=g.make_sampler(temp=0),
                      logits_processors=[g.constrained_logits(vocab, grammar)]))
                if generated[-1].finish_reason != 'stop':
                    raise ValueError('Grammar did not complete')
                answers.append(''.join(p.text for p in generated))
            out[mode] = answers
            print('Decoded', mode, len(idx))
    finally:
        net.lm_head = original
    if out['previous'] != out['zero']:
        raise ValueError('Zero update changed decoding')
    return {k:[json.loads(x)['output'] for x in v] for k,v in out.items()}


def zero_state(features):
    dim = features['hidden'].shape[1]
    return dict(tokens=features['tokens'], weights=np.zeros((dim+1,len(features['tokens'])),np.float32),
                center=np.zeros(dim,np.float32), scale=np.ones(dim,np.float32))


def main(action):
    started = monotonic()
    if action == 'smoke':
        from p6r_common import materialize
        from p6r_data import parse
        from p6r_training_general import DATA
        data = materialize(list(parse(DATA))[:5])
    else:
        rows, data = checked()
    model, tok = sft.load(41)
    model.freeze()
    model.eval()
    if action in ('smoke', 'extract'):
        features, checks = extract(model, tok, data)
        if action == 'extract':
            path = WORK/'features.npz'
            if not path.exists():
                np.savez(path, **features)
            if any(not np.array_equal(v, np.load(path)[k]) for k,v in features.items()):
                raise ValueError('Changed cached activations')
            seal(REPORT/'features.json', dict(checks, sha=lab.sha(path), messages=digest(data),
                 shape=features['hidden'].shape, lock=lab.sha(REPORT/'training-lock.json')))
            return
        states = dict(previous=None, zero=zero_state(features))
        print(decode(model, tok, data, [0,1], states))
        return
    if action != 'validate':
        raise ValueError(action)
    features = np.load(WORK/'features.npz')
    selection = ev.read(REPORT/'selection.json')
    if lab.sha(WORK/'features.npz') != selection['features']:
        raise ValueError('Feature cache changed')
    states = dict(previous=None, zero=zero_state(features))
    for arm in CANDIDATES:
        path = WORK/f'{arm}.npz'
        if lab.sha(path) != selection[arm]['sha']:
            raise ValueError('Candidate changed')
        states[arm] = np.load(path)
    idx = list({r['family']:i for i,r in enumerate(rows) if r['split']=='dev'}.values())
    decisions = decode(model, tok, data, idx, states)
    evaluation = dict(ids=[rows[i]['id'] for i in idx], selection=lab.sha(REPORT/'selection.json'))
    for mode, outputs in decisions.items():
        state = states[mode] or states['zero']
        x = (features['hidden'][idx]-state['center'])/state['scale']
        y = features['base'][idx]+x@state['weights'][:-1]+state['weights'][-1]
        proxy = [data['options'][i] for i in y.argmax(1)]
        evaluation[mode] = dict(decisions=outputs, proxy=proxy,
              agreement=sum(a==b for a,b in zip(outputs,proxy)),
              correct=sum(rows[i]['chosen']==a for i,a in zip(idx,outputs)))
        print(mode, evaluation[mode]['agreement'], evaluation[mode]['correct'])
    seal(REPORT/'decoder.json', evaluation)
    print('Seconds', monotonic()-started)


if __name__=='__main__':
    main(sys.argv[1])
