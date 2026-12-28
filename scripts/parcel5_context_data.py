"""Phase 5 data preparation. No evaluation labels or prior answers in training inputs."""
from collections import Counter
from pathlib import Path
import json
import sys

import parcel_dialogue_data as old
from parcel16_data import Access, Selection, THROUGH, catalog, describe, offer, resolve, overlap
from parcel5_context_regression import REPORT, WORK, trial, save
from parcel_dialogue_train import SEEDS, HERE, base, dataset, digest, ev, lab, sft

RELATIONS=HERE/'parcel5-context-relations.mjs'
FOLDER=WORK/'evaluation'
MIX={'available':32,'missing data':8,'unknown name':8}


def records():
    groups=ev.read(REPORT/'followups.json')
    if len(groups)!=12 or any(len(v)!=4 or len({r['context'] for r in v})!=1 for v in groups.values()):
        raise ValueError('Unexpected follow-up collection')
    rows={f'{k}/{i}':r for k,v in groups.items() for i,r in enumerate(v,1)}
    if Counter(s['target']['coverage'] for s in rows.values())!=MIX:
        raise ValueError('Unbalanced coverage supervision')
    return rows


def coverage_examples():
    items=[]
    entries=catalog()
    for key,row in records().items():
        q=row['question']
        start=offer(row['context'],entries,Access(),THROUGH)
        prior=resolve(start,Selection(**row['prior']),THROUGH,Access())
        edit=offer(q,entries,Access(),THROUGH,prior)
        if edit.unbound or not any('refine' in v['properties']['measure']['enum'] for v in edit.variants()):
            raise ValueError('Invalid amendment '+key)
        target={k:row['target'][k] for k in ('coverage','status','rank')}
        if target['coverage']=='available':
            choice=Selection(**row['selection'])
            if (choice.measure,choice.status,choice.rank)!=('refine',target['status'],target['rank']):
                raise ValueError('Inconsistent labels '+key)
            result=resolve(edit,choice,THROUGH,Access(),prior)
            if result.missing() and result.missing()==prior.missing():
                raise ValueError('Unfilled input '+key)
        elif row['selection'] is not None:
            raise ValueError('Unsupported amendment has a selection')
        items.append(dict(id=key,offer=dict(input=edit.message(q,describe(prior)),schema=edit.schema(),
                          outcomes=edit.outcomes()),inspect=row['inspect'],amend=True,
                          output='continue previous request',target=target))
    return items


def references():
    source={k.split('/',1)[1]:r for k,r in old.records()}
    refs=[]
    groups={}
    for key,row in (source|records()).items():
        groups.setdefault(row['context'],[]).append(key)
    branches=ev.read(REPORT/'relations.json')
    original={r['context'] for r in source.values()}
    anchors={source[key]['context'] for key,*_ in branches}
    other=sorted(original-anchors,key=digest)+sorted(set(groups)-original,key=digest)[:6]
    rows=source|records()
    def pair(key,history,continuation,contrast,label):
        refs.extend([dict(id=f'relation/{key}/follow',previousRequest=history,question=continuation,
                          target={'relation':'continuation'}),
                     dict(id=f'relation/{key}/contrast',previousRequest=history,question=contrast,
                          target={'relation':label})])
    # Exactly one positive and one contrast per history. Both lengths include
    # ambiguous and independent requests. Keep topic-dependent branches together.
    for i,(anchor,follow,a,b,c,uncertain) in enumerate(branches):
        prior=source[anchor]
        if not prior['selection']:
            raise ValueError('History contains a rejected turn')
        context=prior['context']
        review=[(a,'independent'),(uncertain,'ambiguous')]
        if i%4==0:
            review.reverse()
        pair(anchor,context+'\n'+prior['question'],follow,*review[0])
        singles=[(context,*review[1]),(other[2*i],b,'independent'),(other[2*i+1],c,'independent')]
        for prompt,q,label in singles:
            key=min(groups[prompt],key=digest)
            pair('single/'+key,prompt,rows[key]['question'],q,label)
    if len({r['previousRequest'] for r in refs})!=56:
        raise ValueError('History pairing mismatch')
    if Counter(r['target']['relation'] for r in refs)!={'continuation':56,'independent':42,'ambiguous':14}:
        raise ValueError('Unbalanced reference supervision')
    return refs


def history():
    past=old.old_questions()
    past.extend(row[k] for _,row in old.records() for k in ('context','question'))
    past.extend(q for c in ev.read(trial.FOLDER/'unseen-keys.json') for q in c['turns'])
    return past


def additions():
    items={k+'/'+field:v[field] for k,v in records().items() for field in ('context','question')}
    items.update({f'{a}/{i}':q for a,*qs in ev.read(REPORT/'relations.json') for i,q in enumerate(qs)})
    if len(set(items.values()))!=12+48+70:
        raise ValueError('Duplicate training text')
    return items


def spans_input():
    prompts=old.prompts(coverage_examples())+old.node(RELATIONS,references())
    if len({p['id'] for p in prompts})!=len(prompts):
        raise ValueError('Duplicate span ID')
    return prompts


def inspect():
    from llguidance import LLMatcher
    from mlx_lm import stream_generate
    from mlx_lm.sample_utils import make_sampler
    from local_ai_qlora import constrained_logits, grammar_tokenizer, generation_prompt
    trial.check()
    prompts=spans_input()
    model,tok=sft.load(41)
    model.eval()
    vocab=grammar_tokenizer(tok._tokenizer,lab.MODEL,tok.eos_token_ids)
    spans={}
    for row in prompts:
        messages=[lab.message('system',row['system']),lab.message('user',row['user'])]
        schema=row['schema']
        grammar=LLMatcher.grammar_from_json_schema(schema)
        output=[]
        for part in stream_generate(model,tok,generation_prompt(tok,messages),max_tokens=256,
                                    sampler=make_sampler(temp=0),
                                    logits_processors=[constrained_logits(vocab,grammar)]):
            output.append(part.text)
        key,=schema['properties']
        span=json.loads(''.join(output))[key]
        if part.finish_reason!='stop' or span not in schema['properties'][key]['enum']:
            raise ValueError('Unverified span')
        spans[row['id']]=span
        if len(spans)%20==0:
            print('Generated stock spans',len(spans),flush=True)
    save(REPORT/'spans.json',dict(prompts=digest(prompts),spans=spans))


def build():
    trial.check()
    highlights=ev.read(REPORT/'spans.json')
    if highlights['prompts']!=digest(spans_input()):
        raise ValueError('Stock input mismatch')
    spans=highlights['spans']
    cov=old.node(old.MATERIALIZER,[r|dict(inspect=spans[r['id']]) for r in coverage_examples()])
    refs=old.node(RELATIONS,[r|dict(focus=spans[r['id']]) for r in references()])
    train=dataset('dialogue')+cov+refs
    if len(train)!=448 or len({r['id'] for r in train})!=448 or len({r['user'] for r in train})!=448:
        raise ValueError('Invalid training population')
    files=[Path(__file__),HERE/'parcel5_context_train.py',HERE/'parcel5_context_regression.py',
           RELATIONS,old.MATERIALIZER,old.INSPECT,trial.DATA/'training-lock.json',
           REPORT/'protocol.md',REPORT/'spans.json',*[REPORT/(name+ext) for name in ('relations','followups')
           for ext in ('.md','.json')]]
    lock=dict(baseline=trial.verify(),sources={str(p.relative_to(lab.ROOT)):lab.sha(p) for p in files},
              training=digest(train),max_overlap_history=overlap(additions(),history()),
              coverage=old.summarize(train[:-len(refs)]),relation=Counter(r['target']['relation'] for r in refs))
    save(REPORT/'training.json',train)
    save(REPORT/'training-lock.json',lock)
    print(lock['coverage'],lock['relation'],flush=True)


def checked():
    lock=ev.read(REPORT/'training-lock.json')
    rows=ev.read(REPORT/'training.json')
    if (trial.verify()!=lock['baseline'] or digest(rows)!=lock['training'] or
            any(lab.sha(lab.ROOT/p)!=h for p,h in lock['sources'].items()) or rows[:288]!=dataset('dialogue')):
        raise ValueError('Training material changed')
    return rows


def validate():
    trial.check()
    rows=old.node(old.MATERIALIZER,coverage_examples())
    print('Reviewed',old.summarize(rows),'stock requests',len(spans_input()),flush=True)
    print('New v history',overlap(additions(),history()),flush=True)


if __name__=='__main__':
    {'inspect':inspect,'lock':build,'validate':validate}[sys.argv[1]]()
