"""Validate real planner transitions and materialize the frozen inventory task offline."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import subprocess
import sys

from parcel16_data import (Access, BENCH, CASES, MATERIALIZER, Selection, THROUGH,
                           catalog, describe, history, offer, overlap, resolve)
from parcel_dialogue_train import DATA, ROOT, HERE, SEEDS, base, digest, ev, lab, sft, validate_base

PARTS = ('bounds','clarifications')
INSPECT = HERE/'parcel-dialogue-inspect.mjs'
NEW_CASES = HERE/'parcel16-dialogue-cases.py'


def old_questions():
    old=history()+[json.loads(r['user'])['question'] for r in base.checked()]
    for name in (CASES.name,'parcel16-probes.py'):
        old.extend(q for c in BENCH['generated'](name) for q in c['turns'])
    return old


def records():
    for part in PARTS:
        data=ev.read(DATA/(part+'.json'))
        counts=Counter()
        for family,rows in data.items():
            for i,r in enumerate(rows):
                counts[r['target']['coverage']]+=1
                yield f'{part}/{family}/{i+1}',r
        if counts!={'available':48,'missing data':12,'unknown name':12}:
            raise ValueError((part,counts))


def requests():
    out=[]
    entries=catalog()
    access=Access()
    for key,r in records():
        spec=offer(r['context'],entries,access,THROUGH)
        prior=resolve(spec,Selection(**r['prior']),THROUGH,access)
        q=r['question']
        edit=offer(q,entries,access,THROUGH,prior)
        if edit.unbound or not any('refine' in v['properties']['measure']['enum'] for v in edit.variants()):
            raise ValueError('No usable edit grammar '+key)
        target=r['target']
        if target['coverage']=='available':
            selection=Selection(**r['selection'])
            if (selection.measure!='refine' or selection.status!=target['status'] or
                    selection.rank!=target['rank']):
                raise ValueError('Inconsistent amendment '+key)
            after=resolve(edit,selection,THROUGH,access,prior)
            if after.missing() and after.missing()==prior.missing():
                raise ValueError('Required field unchanged '+key)
        elif r['selection'] is not None:
            raise ValueError('Unexpected execution '+key)
        # Keep target field order identical to the application grammar.
        target={k:target[k] for k in ('coverage','status','rank')}
        out.append(dict(id=key,offer=dict(input=edit.message(q,describe(prior)),
                        schema=edit.schema(),outcomes=edit.outcomes()),
                        inspect=r['inspect'],output='continue previous request',amend=True,target=target))
    if len(set(r['id'] for r in out))!=len(out):
        raise ValueError('Repeated source ID')
    return out


def node(script,items):
    result=json.loads(subprocess.check_output(['node',script],input=json.dumps(items).encode()))
    if [r['id'] for r in result]!=[r['id'] for r in items]:
        raise ValueError('Missing inventory request')
    return result


def prompts(items):
    return node(INSPECT,[{k:r[k] for k in ('id','offer','output')} for r in items])


def inspect_stock():
    from llguidance import LLMatcher
    from mlx_lm import stream_generate
    from mlx_lm.sample_utils import make_sampler
    from local_ai_qlora import constrained_logits, grammar_tokenizer, generation_prompt
    validate_base()
    items=prompts(requests())
    model,tok=sft.load(41)
    model.eval()
    vocab=grammar_tokenizer(tok._tokenizer,lab.MODEL,tok.eos_token_ids)
    spans={}
    for row in items:
        messages=[lab.message('system',row['system']),lab.message('user',row['user'])]
        schema=row['schema']
        grammar=LLMatcher.grammar_from_json_schema(schema)
        output=[]
        for part in stream_generate(model,tok,generation_prompt(tok,messages),max_tokens=256,
                                    sampler=make_sampler(temp=0),
                                    logits_processors=[constrained_logits(vocab,grammar)]):
            output.append(part.text)
        span=json.loads(''.join(output))['inspect']
        if part.finish_reason!='stop' or span not in schema['properties']['inspect']['enum']:
            raise ValueError('Invalid model span')
        spans[row['id']]=span
        if len(spans)%24==0:
            print('Stock spans',len(spans),flush=True)
    sft.dump(DATA/'highlights.json',dict(requests=digest(items),spans=spans))


def substitute(old,new):
    """Select half of each source by stable hash. Keep both views of each catalog pair together."""
    buckets=defaultdict(list)
    for row in old:
        family=row['id'].split('-')[0]
        buckets[family,row['target']['coverage']].append(row['id'])
    def priority(key):
        return digest(key.removesuffix('-full').removesuffix('-partial'))
    slots=defaultdict(list)
    for (_,label),ids in buckets.items():
        slots[label].extend(sorted(ids,key=priority)[:len(ids)//2])
    mapping={}
    for label,ids in slots.items():
        source=[r for r in new if r['target']['coverage']==label]
        for slot,r in zip(sorted(ids,key=digest),sorted(source,key=lambda r:digest(r['id'])),strict=True):
            mapping[slot]=r
    if len(mapping)!=len(new) or len(new)!=144:
        raise ValueError('Incomplete slot matching')
    rows=[(mapping[r['id']]|dict(id=r['id'])) if r['id'] in mapping else r for r in old]
    if len({r['user'] for r in rows})!=len(rows):
        raise ValueError('Repeated model input')
    if any(base.batches(old,s)!=base.batches(rows,s) for s in SEEDS):
        raise ValueError('Permutation changed')
    return rows,{k:r['id'] for k,r in mapping.items()}


def split_checks():
    old=old_questions()
    additions={key+'/'+field:r[field] for key,r in records() for field in ('context','question')}
    questions=[r['question'] for _,r in records()]
    if len(set(questions))!=len(questions):
        raise ValueError('Duplicate reply across training sources')
    new=BENCH['generated'](NEW_CASES.name)
    holdout={f"{c['id']}/{i}":q for c in new for i,q in enumerate(c['turns'])}
    return dict(historical_turns=len(old),unique_contexts=len({r['context'] for _,r in records()}),
                new_training_vs_history=overlap(additions,old),test_vs_history=overlap(holdout,old),
                test_vs_new_training=overlap(holdout,additions.values()),test=digest(new))


def summarize(rows):
    content=[json.loads(r['user']) for r in rows]
    return dict(nonempty_bounds=sum(bool(d['same_bound']) for d in content),
                short=sum(len(d['question'].split())<8 for d in content),
                unnamed=Counter(r['target']['coverage'] for r,d in zip(rows,content,strict=True)
                                if not d['entities']),
                coverage=Counter(r['target']['coverage'] for r in rows))


def build(lock=False):
    old=validate_base()
    items=requests()
    reviewed=node(MATERIALIZER,items)
    print('Checked',summarize(reviewed),flush=True)
    split=split_checks()
    print('Splits',split,flush=True)
    if not lock:
        return
    spans=ev.read(DATA/'highlights.json')
    if spans['requests']!=digest(prompts(items)):
        raise ValueError('Different inspection inputs')
    new=node(MATERIALIZER,[r|dict(inspect=spans['spans'][r['id']]) for r in items])
    rows,mapping=substitute(old,new)
    files=[Path(__file__),HERE/'parcel_dialogue_train.py',INSPECT,MATERIALIZER,
           DATA/'protocol.md',DATA/'highlights.json',base.DATA/'batch-lock.json',NEW_CASES,
           *[DATA/(name+ext) for name in PARTS for ext in ('.md','.json')]]
    record=dict(training=digest(rows),control=digest(old),mapping=mapping,split=split,
                changed_spans=sum(r['inspect']!=spans['spans'][r['id']] for r in items),
                before=summarize(old),after=summarize(rows),new=summarize(new),
                sources={str(p.relative_to(lab.ROOT)):lab.sha(p) for p in files})
    sft.dump(DATA/'training.json',rows)
    sft.dump(DATA/'training-lock.json',record)
    print('Locked',record['after'],flush=True)


if __name__=='__main__':
    {'check':build,'inspect':inspect_stock,'lock':lambda:build(True)}[sys.argv[1]]()
