"""Offline teacher-forced decision features and live greedy development checks."""
from collections import defaultdict, Counter
from os.path import commonprefix
import json
import sys
from time import monotonic

from pre7_common import TASKS, WORK, REPORT, branches, checked, digest, ev, lab, seal, sft
from parcel6_landscape import block
from p6r_head import project


def serialize(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'))


def alternatives(row):
    """Enumerate legal siblings after each gold field prefix, without using later fields to prune."""
    target = row['target']
    prefix = {}
    for key,value in target.items():
        tried = {value}
        for rules in branches(row['schema']):
            if (list(rules)[:len(prefix)+1]!=[*prefix,key] or
                    any(v not in rules[k]['enum'] for k,v in prefix.items())):
                continue
            if row['task']=='verify' and key=='missing':
                continue
            for option in rules[key]['enum']:
                if option in tried:
                    continue
                tried.add(option)
                # Complete a legal JSON for tokenization only. After the first
                # divergence no token in this alternative contributes training data.
                suffix = {k:(target[k] if target.get(k) in f['enum'] else f['enum'][0])
                          for k,f in rules.items() if k not in prefix and k!=key}
                yield key, {**prefix,key:option,**suffix}
        prefix[key] = value


def decisions(row,encode):
    gold = encode(serialize(row['target']))
    nodes = {}
    for key,obj in alternatives(row):
        other = encode(serialize(obj))
        i = len(commonprefix([gold,other]))
        if i==min(len(gold),len(other)):
            raise ValueError('Non-unique completed token path')
        field,children = nodes.setdefault(i,(key,{gold[i]}))
        if key!=field:
            raise ValueError('Overlapping decision fields')
        children.add(other[i])
    return gold, [(i,field,gold[i],sorted(children)) for i,(field,children) in sorted(nodes.items())]


def messages(r):
    return [lab.message('system',r['prompt']),lab.message('user',r['user'])]


def encode(tok,rows):
    examples, vocabulary = [],set()
    for i,r in enumerate(rows):
        text = messages(r)
        context = lab.prompt(tok,text)
        gold, nodes = decisions(r,lambda s:tok.encode(s,add_special_tokens=False))
        full = lab.prompt(tok,text+[lab.message('assistant',serialize(r['target']))])
        if context+gold!=full[:-1] or full[-1] not in tok.eos_token_ids or len(full)>8192:
            raise ValueError('Teacher-forced chat template mismatch '+r['id'])
        if not nodes:
            continue
        for _,_,_,children in nodes:
            vocabulary.update(children)
        steps = [(len(context)+j-1,field,y,children) for j,field,y,children in nodes]
        examples.append((i,full[:steps[-1][0]+1],steps))
    return examples,sorted(vocabulary)


def write_npz(path, data):
    import numpy as np
    if not path.exists():
        tmp = path.with_suffix('.pending')
        with tmp.open('wb') as stream:
            np.savez(stream,**data)
        tmp.replace(path)
    with np.load(path) as saved:
        if any(not np.array_equal(saved[k],v) for k,v in data.items()):
            raise ValueError('Different feature or model state '+path.name)


def extract(model,tok,rows,task):
    import mlx.core as mx
    import numpy as np
    t0 = monotonic()
    examples,tokens = encode(tok,rows)
    print(task,'examples',len(examples),'projection rows',len(tokens),flush=True)
    if not examples or not tokens:
        raise ValueError('No free choices')
    shared = commonprefix([e[1] for e in examples])
    shared = shared[:min(e[2][0][0] for e in examples)]
    if not shared:
        raise ValueError('No shared prompt')
    net = model.language_model
    embed = net.model.embed_tokens
    _,prefix = block(model,model.layers,embed(mx.array([shared])))
    # Right padding is after the last scored position. Sorting reduces padding.
    order = sorted(range(len(examples)),key=lambda i:len(examples[i][1]))
    vocab = mx.array(tokens)
    positions = {v:i for i,v in enumerate(tokens)}
    stride = 8
    parts = WORK/'parts'/task
    parts.mkdir(exist_ok=True,parents=True)
    bundle = digest([lab.sha(REPORT/'training-lock.json'),task,tokens,order])
    batches, keep, labels, owners, fields = [],[],[],[],[]
    offsets = {}
    for i in range(0,len(order),stride):
        batch = [examples[j] for j in order[i:i+stride]]
        chunk = [ids[len(shared):] for _,ids,_ in batch]
        row, col = [],[]
        for j,(owner,ids,steps) in enumerate(batch):
            offsets[owner] = len(owners)
            for pos,key,y,options in steps:
                row.append(j)
                col.append(pos-len(shared))
                keep.append([v in options for v in tokens])
                labels.append(positions[y])
                owners.append(owner)
                fields.append(key if key in ('measure','calendar','rank','group_by','status','verdict','relation') else 'literal')
        path = parts/f'{bundle}-{i}.npz'
        if not path.exists():
            width = max(map(len,chunk))
            x = mx.array([v+[0]*(width-len(v)) for v in chunk])
            h,_ = block(model,model.layers,embed(x),prefix)
            final = net.model.norm(h[mx.array(row),mx.array(col)])
            logits = net.lm_head(final)[:,vocab]
            values = dict(hidden=np.array(final.astype(mx.float32)),base=np.array(logits.astype(mx.float32)))
            write_npz(path,values)
        with np.load(path) as fp:
            batches.append((fp['hidden'],fp['base']))
        if i%80==0 or i+stride>=len(order):
            print('Features',task,i+len(batch),'/',len(order),round(monotonic()-t0,1),'s',flush=True)
    h,z = (np.concatenate(a) for a in zip(*batches))
    keep = np.array(keep)
    if len(z)!=len(labels) or not np.isfinite(h).all() or not np.isfinite(z).all():
        raise ValueError('Invalid activation cache')
    diffs,matched = [],[]
    for i in np.linspace(0,len(order)-1,min(10,len(order)),dtype=int):
        owner,ids,steps = examples[order[i]]
        # Single-prompt pass without the shared cache.
        pos = steps[-1][0]
        k = offsets[owner]+len(steps)-1
        exact = np.array(model(mx.array([ids]))[0,pos,vocab].astype(mx.float32))[keep[k]]
        batched = z[k,keep[k]]
        diffs.append(float(np.abs(exact-batched).max()))
        matched.append(bool(exact.argmax()==batched.argmax()))
    if max(diffs)>2 or sum(matched)<.8*len(matched):
        raise ValueError(('Inspect uncached logits',diffs,matched))
    path = WORK/(task+'-features.npz')
    write_npz(path,dict(hidden=h,base=z,mask=keep,tokens=np.array(tokens,dtype=np.int32),
                         labels=np.array(labels),owners=np.array(owners),fields=np.array(fields)))
    info = dict(lock=lab.sha(REPORT/'training-lock.json'),sha=lab.sha(path),task=task,
                rows=len(rows),examples=len(order),fields=Counter(fields),nodes=len(labels),
                vocabulary=tokens,shared_tokens=len(shared),checks=len(matched),
                matching=sum(matched),max_abs=max(diffs))
    seal(REPORT/(task+'-features.json'),info)
    print('Verified features',task,info['nodes'],info['matching'],'/',info['checks'],flush=True)


def sample(rows):
    # Spread evenly across families, using only IDs to order within each group.
    groups = defaultdict(list)
    for i,r in enumerate(rows):
        if r['split']=='dev':
            groups[r['family']].append(i)
    groups = [sorted(g,key=lambda i:digest(rows[i]['id'])) for _,g in sorted(groups.items(),key=lambda p:digest(p[0]))]
    if rows[0]['task']=='verify':
        # Visit every family before taking a second pair. One request, two plans.
        pairs = []
        for g in groups:
            by_q = defaultdict(list)
            for i in g:
                by_q[json.loads(rows[i]['user'])['question']].append(i)
            for pair in by_q.values():
                if len(pair)!=2 or sum(rows[i]['target']['verdict']=='correct' for i in pair)!=1:
                    raise ValueError('Expected matched verification pair')
            pairs.append(list(by_q.values()))
        return [i for j in range(min(map(len,pairs))) for group in pairs for i in group[j]][:24]
    return [g[j] for j in range(max(map(len,groups))) for g in groups if j<len(g)][:24]


def safeguards(task,targets,predictions):
    subset = {
        'verify': ('verdict','correct','correct'),
        'relation': ('relation','independent','continuation'),
        'plan': ('measure','unsupported','unsupported')
    }
    if task not in subset:
        return dict(n=0,errors=0)
    field,truth,match = subset[task]
    relevant = [p for t,p in zip(targets,predictions,strict=True) if t[field]==truth]
    def error(p):
        if task=='relation':
            return p.get(field)==match
        return p.get(field)!=match or (task=='verify' and p.get('missing')!='none')
    return dict(n=len(relevant),errors=sum(map(error,relevant)))


def safe(task,old,new,live=False):
    if new['n']!=old['n']:
        raise ValueError('Unpaired checks')
    if not new['n']:
        return task=='duration'
    if task=='verify':
        return new['errors']==0 if live else new['errors']<=.05*new['n']
    return new['errors']<=old['errors']+(.05*new['n'] if task=='plan' else 0)


def validate(model,tok,rows,task):
    import guide_mlx as g
    import numpy as np
    from copy import deepcopy

    fit = ev.read(REPORT/f'{task}-fit.json')
    path = WORK/f'{task}-model.npz'
    if lab.sha(path)!=fit['model'] or lab.sha(REPORT/'training-lock.json')!=fit['lock']:
        raise ValueError('Changed model')
    with np.load(path) as src:
        state = dict(src)
    zero = dict(state,weights=np.zeros_like(state['weights']))
    vocab = g.grammar_tokenizer(tok._tokenizer,lab.MODEL,tok.eos_token_ids)
    net = model.language_model
    original = net.lm_head
    idx = sample(rows)
    output = {}
    try:
        g.model = model
        g.topic_cache.cache_clear()
        for name,values in [('base',None),('zero',zero),('trained',state)]:
            net.lm_head = original if values is None else project(original,values)
            texts = []
            for i in idx:
                r = rows[i]
                grammar = g.LLMatcher.grammar_from_json_schema(r['schema'])
                inp = messages(r)
                ids = g.generation_prompt(tok,inp)
                cache = None
                if r['prompt'].startswith(('Select the logistics concept','You are the semantic planner','Audit a proposed analytics')):
                    prefix = g.generation_prompt(tok,inp[:1])
                    if ids[:len(prefix)]==prefix and len(ids)>len(prefix):
                        cache = deepcopy(g.topic_cache(tuple(prefix)))
                        ids = ids[len(prefix):]
                parts = list(g.stream_generate(model,tok,ids,max_tokens=256,sampler=g.make_sampler(temp=0),
                    prompt_cache=cache,logits_processors=[g.constrained_logits(vocab,grammar)]))
                if parts[-1].finish_reason!='stop':
                    raise ValueError('Incomplete JSON')
                texts.append(''.join(p.text for p in parts))
            output[name] = texts
            print('Decoded',task,name,len(texts),flush=True)
    finally:
        net.lm_head = original
        g.topic_cache.cache_clear()
    if output['base']!=output['zero']:
        raise ValueError('Zero residual changed the decoder')
    targets = [rows[i]['target'] for i in idx]
    result = dict(task=task,ids=[rows[i]['id'] for i in idx],targets=targets,zero_parity=True,
                  fit=lab.sha(REPORT/f'{task}-fit.json'))
    for name in ('base','trained'):
        preds = list(map(json.loads,output[name]))
        result[name] = dict(predictions=preds,correct=sum(a==b for a,b in zip(targets,preds)),
                            guard=safeguards(task,targets,preds))
    a,b = result['base'],result['trained']
    result['eligible'] = bool(fit['eligible'] and b['correct']>=a['correct'] and safe(task,a['guard'],b['guard'],True))
    seal(REPORT/f'{task}-decoder.json',result)
    print('Decoder result',task,a['correct'],b['correct'],'admit',result['eligible'],flush=True)


def main(action,tasks):
    checked()
    model,tok = sft.load(41)
    model.freeze()
    model.eval()
    for task in tasks:
        if task not in TASKS:
            raise ValueError(task)
        rows = ev.read(WORK/f'{task}.json')
        if action=='extract':
            extract(model,tok,rows,task)
        elif action=='validate':
            validate(model,tok,rows,task)
        else:
            raise ValueError(action)


if __name__=='__main__':
    main(sys.argv[1],sys.argv[2:] or TASKS)
