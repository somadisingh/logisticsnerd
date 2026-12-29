"""Regularized final-projection fits. No evaluation questions or answers enter this process."""
import os
os.environ['VECLIB_MAXIMUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
from collections import defaultdict
from itertools import product
from statistics import mean
import sys

import numpy as np

from p6r_common import (METHODS, RATES, PASSES, SEEDS, CANDIDATES, REPORT, WORK, checked,
                        ev, lab, digest, seal)


def logp(z):
    a = z - z.max(axis=1, keepdims=True)
    return a - np.log(np.exp(a).sum(axis=1, keepdims=True))


def objective(method, w, x, base, pos, neg):
    i = np.arange(len(x))
    delta = x @ w
    logits = base + delta
    loss = np.zeros(len(x))
    grad = np.zeros_like(logits)
    if method in ('supervised', 'anchored'):
        lp, ref = logp(logits), logp(base)
        p, p0 = np.exp(lp), np.exp(ref)
        loss += -lp[i, pos] + .05*(p0*(ref-lp)).sum(axis=1)
        grad += p + .05*(p-p0)
        grad[i, pos] -= 1
    if method in ('dpo', 'pair', 'anchored'):
        score, beta = (logits, 1.) if method == 'pair' else (delta, .5)
        margin = beta*(score[i, pos] - score[i, neg])
        loss += np.logaddexp(0., -margin)
        slope = -beta*np.exp(-np.logaddexp(0., margin))
        grad[i, pos] += slope
        grad[i, neg] -= slope
    if method not in METHODS:
        raise ValueError(method)
    pen = .025*np.square(w[:-1]).sum()
    g = (x.T @ grad)/len(x)
    g[:-1] += .05*w[:-1]
    return float(loss.mean()+pen), g


def batches(pos, rng):
    groups = [rng.permutation(np.flatnonzero(pos==v)) for v in np.unique(pos)]
    if len(groups)!=9 or set(map(len,groups))!={60}:
        raise ValueError('Unbalanced training set')
    return np.column_stack(groups).reshape(-1,27)


def measure(w, validation, groups, unsafe):
    x, base, chosen, rejected = validation
    i = np.arange(len(x))
    delta = x @ w
    delta -= delta.mean(axis=1, keepdims=True)
    score = base + delta
    selected = score.argmax(axis=1)
    hit = selected==chosen
    risky = unsafe[chosen] & ~unsafe[selected]
    refusal = ~unsafe[chosen] & unsafe[selected]
    utility = hit.astype(int)-risky.astype(int)
    margin = score[i,chosen]-score[i,rejected]
    per_family = {k:float(utility[v].mean()) for k,v in groups.items()}
    return dict(utility=mean(per_family.values()), family=per_family,
                nll=float(-logp(score)[i,chosen].mean()), correct=int(hit.sum()),
                risky=int(risky.sum()), false_block=int(refusal.sum()),
                pair_wins=int((margin>0).sum()), mean_margin=float(margin.mean()),
                rms_delta=float(np.sqrt(np.square(delta).mean())), predictions=selected.tolist())


def write_weights(path, weights):
    if not path.exists():
        np.save(path, weights)
    if not np.array_equal(weights,np.load(path)):
        raise ValueError('Nonreproducible checkpoint ' + path.name)
    return lab.sha(path)


def optimize(method, rate, seed, train, validate):
    root = WORK/'epochs'
    root.mkdir(exist_ok=True)
    rng = np.random.default_rng(seed)
    x, base, pos, neg = train
    w = np.zeros((x.shape[1], base.shape[1]))
    first, second = np.zeros_like(w), np.zeros_like(w)
    steps, snapshots = [], []
    for epoch in range(1,max(PASSES)+1):
        for batch in batches(pos, rng):
            t = len(steps)+1
            loss,g = objective(method,w,*(a[batch] for a in train))
            norm = float(np.sqrt(np.square(g).sum()))
            if norm > 10:
                g *= 10/norm
            first = .9*first+.1*g
            second = .999*second+.001*g*g
            update = rate*(first/(1-.9**t))/(np.sqrt(second/(1-.999**t))+1e-8)
            w -= update
            steps.append(dict(step=t, epoch=epoch, loss=loss, grad=norm,
                              update=float(np.sqrt(np.square(update).sum())), batch=batch.tolist()))
        validation = validate(w)
        snap = dict(epoch=epoch, loss=objective(method, w, *train)[0], **validation)
        if epoch in PASSES:
            path = root/f'{method}-{rate}-{seed}-{epoch}.npy'
            snap.update(path=path.name, sha=write_weights(path, w))
        snapshots.append(snap)
    print(method, rate, seed, 'dev correct', [v['correct'] for v in snapshots], flush=True)
    return dict(method=method, rate=rate, seed=seed, steps=steps, epochs=snapshots)


def grid(runs):
    records = defaultdict(list)
    for run in runs:
        for item in run['epochs']:
            if item['epoch'] in PASSES:
                records[run['method'],run['rate'],item['epoch']].append(item)
    scores = []
    for (method, rate, epoch), samples in records.items():
        if len(samples)!=len(SEEDS):
            raise ValueError('Incomplete seed grid')
        scores.append(dict(method=method, rate=rate, epoch=epoch,
            utility=mean(s['utility'] for s in samples), worst=min(s['utility'] for s in samples),
            nll=mean(s['nll'] for s in samples), correct=mean(s['correct'] for s in samples),
            paths=[s['path'] for s in samples]))
    return sorted(scores, key=lambda s:(-round(s['utility'],12),-round(s['worst'],12),s['nll'],
                                        s['epoch'],s['rate'],s['method']))


def fit():
    rows, data = checked()
    info = ev.read(REPORT/'features.json')
    path = WORK/'features.npz'
    if (info['sha']!=lab.sha(path) or info['messages']!=digest(data)
            or info['lock']!=lab.sha(REPORT/'training-lock.json')):
        raise ValueError('Unverified activations')
    features = np.load(path)
    hidden = features['hidden'].astype(float)
    base = features['base'].astype(float)
    options = data['options']
    if len(hidden)!=len(rows) or base.shape!=(len(rows),len(options)):
        raise ValueError('Misaligned activations')
    chosen, rejected = (np.array([options.index(r[key]) for r in rows]) for key in ('chosen','rejected'))
    train, dev = (np.array([r['split']==s for r in rows]) for s in ('train','dev'))
    center = hidden[train].mean(axis=0)
    scale = np.maximum(.1,hidden[train].std(axis=0))
    x = np.column_stack(((hidden-center)/scale, np.ones(len(hidden))))
    groups = defaultdict(list)
    for i,r in enumerate(r for r in rows if r['split']=='dev'):
        groups[r['family']].append(i)
    if len(groups)!=27 or set(map(len,groups.values()))!={5}:
        raise ValueError('Check validation grouping')
    unsafe = np.array([s in ('guide','unavailable') for s in options])
    def part(mask):
        return tuple(a[mask] for a in (x,base,chosen,rejected))
    training, validation = part(train),part(dev)
    def validate(w):
        return measure(w,validation,groups,unsafe)
    zero = np.zeros((x.shape[1],base.shape[1]))
    previous = validate(zero)
    initial = {m:objective(m,zero,*training)[0] for m in METHODS}
    runs = [optimize(*setting, training, validate) for setting in product(METHODS,RATES,SEEDS)]
    scores = grid(runs)
    seal(WORK/'trace.json', dict(previous=previous, initial=initial, runs=runs, scores=scores))
    selection = dict(lock=info['lock'], features=info['sha'], trace=lab.sha(WORK/'trace.json'),
                     options=options, previous=previous, initial=initial, grid=scores)
    for arm in CANDIDATES:
        winner = next(s for s in scores if (s['method']=='supervised')==(arm=='supervised'))
        weights = np.mean([np.load(WORK/'epochs'/p) for p in winner['paths']],axis=0)
        path = WORK/f'{arm}.npz'
        state = dict(center=center.astype('f'),scale=scale.astype('f'),tokens=features['tokens'],
                     weights=weights.astype('f'))
        if not path.exists():
            np.savez(path,**state)
        if any(not np.array_equal(v,np.load(path)[k]) for k,v in state.items()):
            raise ValueError('Changed submission')
        selection[arm] = dict(winner, sha=lab.sha(path), ensemble=validate(state['weights']))
        print(arm, winner, 'averaged correct', selection[arm]['ensemble']['correct'])
    seal(REPORT/'selection.json', selection)


def derivative_check():
    rng = np.random.default_rng(14)
    x,w,z = (rng.normal(size=shape) for shape in ((14,7),(7,9),(14,9)))
    pos = rng.integers(9,size=14)
    neg = (pos+1)%9
    for method in METHODS:
        cost,g = objective(method,w,x,z,pos,neg)
        for _ in range(12):
            d = rng.normal(size=w.shape)
            a,b = (objective(method,w+sign*1e-5*d,x,z,pos,neg)[0] for sign in (1,-1))
            np.testing.assert_allclose((a-b)/2e-5,(g*d).sum(),atol=1e-8)
        if method=='dpo':
            np.testing.assert_allclose(objective(method,w*0,x,z,pos,neg)[0],np.log(2))
        print('Checked', method, cost)
    for seed in SEEDS:
        order = batches(np.repeat(np.arange(9),60),np.random.default_rng(seed))
        assert np.array_equal(np.sort(order.ravel()),np.arange(540))
        assert all(np.all(np.bincount(row//60)==3) for row in order)


if __name__=='__main__':
    derivative_check()
    if sys.argv[1:]!=['check']:
        fit()
