"""Supervised cross entropy for conditional choices on a frozen decoder."""
import os
os.environ['VECLIB_MAXIMUM_THREADS']='1'
os.environ['OPENBLAS_NUM_THREADS']='1'
from collections import Counter
from itertools import product
from statistics import mean
import sys

import numpy as np

from pre7_common import (REPORT,WORK,TASKS,SEEDS,RATES,EPOCHS,BATCH,ev,lab,seal,checked)
from pre7_features import safe,write_npz


def log_probs(z,mask):
    z = np.where(mask,z,-1e9)
    z = z-z.max(axis=1,keepdims=True)
    return z-np.log(np.exp(z).sum(axis=1,keepdims=True))


def objective(w,x,z,mask,y,weights):
    ref = log_probs(z,mask)
    lp = log_probs(z+x@w,mask)
    p,q = np.exp(ref),np.exp(lp)
    i = np.arange(len(z))
    losses = -lp[i,y] + .05*np.sum(p*(ref-lp),axis=1)
    weights = weights/weights.sum()
    grad = q+.05*(q-p)
    grad[i,y]-=1.
    g = x.T@(grad*weights[:,None])
    g[:-1] += .05*w[:-1]
    return float(weights@losses+.025*np.square(w[:-1]).sum()),g


def numerical_check():
    rng = np.random.default_rng(74)
    x,z,w = (rng.normal(size=shape) for shape in [(13,11),(13,7),(11,7)])
    mask = rng.random(z.shape)>.5
    mask[:,:2]=True
    y = np.where(mask,z,-np.inf).argmax(axis=1)
    args = (x,z,mask,y,rng.random(13))
    _,g = objective(w,*args)
    for _ in range(15):
        d = rng.normal(size=w.shape)
        plus,minus = (objective(w+sign*1e-5*d,*args)[0] for sign in (1,-1))
        np.testing.assert_allclose((plus-minus)/2e-5,(g*d).sum(),atol=1e-8)
    print('Verified masked gradients',flush=True)


class Dataset:
    def __init__(self,task):
        info = ev.read(REPORT/f'{task}-features.json')
        file = WORK/f'{task}-features.npz'
        if info['lock']!=lab.sha(REPORT/'training-lock.json') or info['sha']!=lab.sha(file):
            raise ValueError('Changed activations')
        with np.load(file) as f:
            self.tokens = f['tokens']
            self.y,self.mask,self.z,self.owner,self.fields = (f[k] for k in ('labels','mask','base','owners','fields'))
            h = f['hidden']
        if not self.mask[np.arange(len(h)),self.y].all() or not (self.mask.sum(1)>1).all():
            raise ValueError('Invalid legal alternatives')
        self.rows = rows = ev.read(WORK/f'{task}.json')
        self.task = task
        self.counts = np.bincount(self.owner,minlength=len(rows))
        self.weight = (1./self.counts[self.owner]).astype('f')
        self.ids = np.flatnonzero(self.counts)
        self.splits = {s:np.array([i for i in self.ids if rows[i]['split']==s]) for s in ('train','dev')}
        # Each example occupies contiguous rows, in length-sorted order.
        unique,start = np.unique(self.owner,return_index=True)
        self.nodes = {i:np.arange(j,j+self.counts[i]) for i,j in zip(unique,start)}
        if any(not np.all(self.owner[a]==i) for i,a in self.nodes.items()):
            raise ValueError('Non-contiguous examples')
        self.train,self.dev = (np.concatenate([self.nodes[i] for i in self.splits[s]]) for s in ('train','dev'))
        self.center = h[self.train].mean(0,dtype='d').astype('f')
        self.scale = np.maximum(.1,h[self.train].std(0,dtype='d')).astype('f')
        self.x = np.column_stack(((h-self.center)/self.scale,np.ones(len(h),dtype='f')))
        self.family = np.unique([rows[i]['family'] for i in self.splits['dev']],return_inverse=True)[1]
        self.shape = (self.x.shape[1],len(self.tokens))
        if task=='relation':
            codes = {int(self.y[self.nodes[i][0]]) for i in self.splits['train']
                     if rows[i]['target']['relation']=='continuation'}
            if len(codes)!=1 or self.counts.max()!=1 or len(self.tokens)!=3:
                raise ValueError('Check reference labels')
            self.continuation = codes.pop()

    def batch(self,w,idx):
        return objective(w,self.x[idx],self.z[idx],self.mask[idx],self.y[idx],self.weight[idx])

    def evaluate(self,w):
        idx = self.dev
        lp = log_probs(self.z[idx]+self.x[idx]@w,self.mask[idx])
        pred = lp.argmax(1)
        hits = pred==self.y[idx]
        start = np.cumsum(self.counts[self.splits['dev']])-self.counts[self.splits['dev']]
        exact = np.logical_and.reduceat(hits,start)
        per_family = np.bincount(self.family,weights=exact)/np.bincount(self.family)
        guard = Counter(n=0,errors=0)
        for n,j in enumerate(self.splits['dev']):
            t = self.rows[j]['target']
            if self.task=='verify' and t['verdict']=='correct' or self.task=='plan' and t['measure']=='unsupported':
                guard['n']+=1
                guard['errors']+=int(not exact[n])
            if self.task=='relation' and t['relation']=='independent':
                guard['n']+=1
                guard['errors']+=int(pred[start[n]]==self.continuation)
        fields = self.fields[idx]
        return dict(score=float(per_family.mean()),correct=int(exact.sum()),examples=len(exact),
                    nll=float(np.average(-lp[np.arange(len(idx)),self.y[idx]],weights=self.weight[idx])),
                    guard=guard, fields={k:[int(hits[fields==k].sum()),int((fields==k).sum())]
                                        for k in np.unique(fields)})

    def train_run(self,seed,rate):
        rng = np.random.default_rng(seed)
        w = np.zeros(self.shape,dtype='f')
        m,v = np.zeros_like(w),np.zeros_like(w)
        steps,epochs = [],[]
        for epoch in range(1,max(EPOCHS)+1):
            ids = rng.permutation(self.splits['train'])
            for j in range(0,len(ids),BATCH):
                t = len(steps)+1
                part = ids[j:j+BATCH]
                idx = np.concatenate([self.nodes[i] for i in part])
                loss,g = self.batch(w,idx)
                norm = float(np.sqrt(np.square(g).sum()))
                if not np.isfinite(norm) or not np.isfinite(loss):
                    raise ValueError('Nonfinite optimization')
                if norm>10:
                    g *= 10/norm
                m = .9*m+.1*g
                v = .999*v+.001*g*g
                delta = rate*(m/(1-.9**t))/(np.sqrt(v/(1-.999**t))+1e-8)
                w -= delta
                steps.append(dict(step=t,epoch=epoch,loss=loss,grad=norm,batch=len(part),
                                  update=float(np.sqrt(np.square(delta).sum()))))
            stats = dict(epoch=epoch,train=self.batch(w,self.train)[0],**self.evaluate(w))
            if epoch in EPOCHS:
                path = WORK/'epochs'/f'{self.task}-{rate}-{seed}-{epoch}.npz'
                write_npz(path,dict(weights=w))
                stats.update(path=path.name,sha=lab.sha(path))
            epochs.append(stats)
        print('Fitted',self.task,rate,seed,[r['correct'] for r in epochs],flush=True)
        return dict(seed=seed,rate=rate,epochs=epochs,steps=steps)


def fit(task):
    (WORK/'epochs').mkdir(exist_ok=True,parents=True)
    data = Dataset(task)
    base = data.evaluate(np.zeros(data.shape,dtype='f'))
    runs = [data.train_run(seed,rate) for rate,seed in product(RATES,SEEDS)]
    grid = []
    for rate,epoch in product(RATES,EPOCHS):
        snaps = [r['epochs'][epoch-1] for r in runs if r['rate']==rate]
        grid.append(dict(rate=rate,epoch=epoch,score=mean(s['score'] for s in snaps),
                         worst=min(s['score'] for s in snaps),nll=mean(s['nll'] for s in snaps),
                         improved=sum(s['score']>base['score']+1e-12 for s in snaps),
                         paths=[s['path'] for s in snaps]))
    grid.sort(key=lambda c:(-round(c['score'],12),-round(c['worst'],12),c['nll'],c['epoch'],c['rate']))
    best = grid[0]
    w = np.mean([np.load(WORK/'epochs'/p)['weights'] for p in best['paths']],axis=0)
    final = data.evaluate(w)
    eligible = (final['score']>base['score']+1e-12 and best['improved']>=2 and
                safe(task,base['guard'],final['guard']))
    model = WORK/f'{task}-model.npz'
    write_npz(model,dict(tokens=data.tokens,center=data.center,scale=data.scale,weights=w))
    trace = WORK/f'{task}-trace.json'
    seal(trace,runs)
    seal(REPORT/f'{task}-fit.json',dict(task=task,lock=lab.sha(REPORT/'training-lock.json'),model=lab.sha(model),
         features=lab.sha(REPORT/f'{task}-features.json'),base=base,grid=grid,trained=final,
         trace=lab.sha(trace),eligible=eligible))
    print('Selection',task,best['rate'],best['epoch'],base['correct'],final['correct'],final['guard'],eligible,flush=True)


if __name__=='__main__':
    numerical_check()
    if sys.argv[1:]!=['check']:
        checked()
        for task in sys.argv[1:] or TASKS:
            fit(task)
