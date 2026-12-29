"""Pre7 experiment inputs and integrity checks. No changes to the installed models."""
from collections import Counter
import json
from pathlib import Path
import re
import unicodedata

import p6r_common as prior
from p6r_common import HERE, SEEDS, baseline, checkpoint, digest, ev, lab, sources, sft, check_sources

REPORT = lab.ROOT/'docs/parcel-pre7'
WORK = lab.CACHE/REPORT.name
FOLDER = WORK/'evaluation'
TASKS = ('duration','plan','relation','verify')
PANELS = ('fresh','prior','everyday','regression')
EPOCHS = (1,2,4,8)
RATES = (.0003,.001)
BATCH = 48
ORIGINAL = prior.WORK/'supervised.npz'


def seal(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        tmp = path.with_suffix(path.suffix+'.writing')
        tmp.write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2)+'\n')
        tmp.replace(path)
    if digest(ev.read(path))!=digest(obj):
        raise ValueError('Changed record '+str(path))


def controls():
    weight = checkpoint(baseline.adapter_paths()['coverage'])
    original = ev.read(prior.REPORT/'evaluation-lock.json')
    if (weight!=original['coverage'] or lab.sha(ORIGINAL)!=original['models']['supervised']
            or lab.sha(prior.REPORT/'evaluation-lock.json')!=ev.read(prior.REPORT/'results.json')['lock']):
        raise ValueError('Previous supervised model changed')
    return dict(coverage=weight,output=lab.sha(ORIGINAL))


def norm(q):
    return ' '.join(unicodedata.normalize('NFKC',q).casefold().split())


def prior_questions():
    items = set()
    old = ev.read(prior.REPORT/'evaluation-lock.json')
    for s in PANELS:
        path = prior.FOLDER/f'{s}.json'
        if lab.sha(path)!=old['sources'][str(path.relative_to(lab.ROOT))]:
            raise ValueError('Changed application questions')
        items.update(norm(q) for c in ev.read(path) for q in c['turns'])
    path = prior.FOLDER/'browser-supervised/run.log'
    if lab.sha(path)!=ev.read(prior.REPORT/'results.json')['browser']['supervised']['receipt']['log']:
        raise ValueError('Browser log changed')
    questions = re.findall(r'(?:\A|\nModel ms [^\n]*\n)([^\n]+) \n',path.read_text())
    if len(questions)!=24:
        raise ValueError('Missing browser questions')
    return items | {norm(q) for q in questions}


def branches(schema):
    return [b['properties'] for b in schema.get('anyOf',[schema])]


def validate(rows, forbidden):
    seen, families, splits, labels, prompts = set(), {}, {}, {}, {}
    counts = {t:Counter() for t in TASKS}
    for r in rows:
        if set(r)!={'id','family','task','prompt','user','schema','target','split'}:
            raise ValueError('Check input fields')
        key, task, split = r['id'],r['task'],r['split']
        if not key or key in seen or split not in ('train','dev') or task not in TASKS:
            raise ValueError('Unexpected or repeated record '+str(key))
        seen.add(key)
        if not r['family'] or families.setdefault((task,r['family']),split)!=split:
            raise ValueError('Split family '+key)
        if prompts.setdefault(task,r['prompt'])!=r['prompt']:
            raise ValueError('Mixed task instructions')
        payload = json.loads(r['user'])
        for q in [payload['question'],*payload.get('previousRequest','').splitlines()]:
            if norm(q) in forbidden or splits.setdefault(norm(q),split)!=split:
                raise ValueError('Overlapping question '+key+' '+q)
        if not r['schema'].get('x-guidance') or not any(
              list(b)==list(r['target']) and all(v in b[k]['enum'] for k,v in r['target'].items())
              for b in branches(r['schema'])):
            raise ValueError('Invalid ordered completion '+key)
        if labels.setdefault(digest([task,r['user'],r['schema']]),r['target'])!=r['target']:
            raise ValueError('Conflicting labels '+key)
        if task=='verify' and r['target']['missing']!='none':
            raise ValueError('Verifier channel mismatch')
        counts[task][split]+=1
    if len(set(prompts.values()))!=len(TASKS) or any(set(d)!={'train','dev'} for d in counts.values()):
        raise ValueError('Missing task or split')
    return dict(counts=counts, families={t:Counter(v for (a,_),v in families.items() if a==t) for t in TASKS},
                unique_requests=len(labels),distinct_questions=len(splits),excluded_turns=len(forbidden),
                prompts={k:digest(v) for k,v in prompts.items()})


def freeze():
    import pre7_plans, pre7_dialog, pre7_verify
    weights = controls()
    rows = pre7_plans.build()+pre7_dialog.build()+pre7_verify.build()
    data = validate(rows,prior_questions())
    files = [REPORT/'plan.md',REPORT/'protocol.md',prior.REPORT/'evaluation-lock.json',
             prior.REPORT/'results.json',lab.ROOT/baseline.MANIFEST]
    files += [HERE/n for n in ('pre7_common.py','pre7_features.py','pre7_fit.py','p6r_head.py',
               'p6r_common.py','parcel6_train.py','parcel6_landscape.py','guide_mlx.py',
               'local_ai_qlora.py','ministral_conversation.py','parcel5_baseline.py','parcel-sft.sh',
               'parcel16_data.py','parcel5-context-relations.mjs')]
    for stem in ('plans','dialog','verify'):
        files.extend(p for p in sorted(HERE.glob('pre7_'+stem+'*')) if p.suffix in ('.py','.mjs'))
    for t in TASKS:
        path = WORK/(t+'.json')
        seal(path,[r for r in rows if r['task']==t])
        files.append(path)
    lock = dict(weights=weights, sources=sources(files), data=data, seed_order=SEEDS, rates=RATES, epochs=EPOCHS,
                batch=BATCH, rows=digest(rows))
    seal(REPORT/'training-lock.json',lock)
    print('Training data verified',data['counts'],data['families'],flush=True)


def checked():
    lock = ev.read(REPORT/'training-lock.json')
    check_sources(lock)
    if lock['weights']!=controls():
        raise ValueError('Changed base model')
    return lock


if __name__=='__main__':
    freeze()
