"""Broad interference diagnostic. No adapter gating, draft selection or deployment."""
import argparse
import json

import check_ministral_phase61_targeted as prior
from parcel_sft import CACHE, DATA, lab, ev, sft, verify
from parcel_sft_model import checkpoint, PRIMARY

OLD = prior.run
FOLDER = CACHE / 'transfer'


def archived():
    stock = ev.read(OLD.prior.PRIOR)['models']['stock'] | ev.read(OLD.PREVIOUS)['models']['stock']
    if stock['legacy'] != ev.read(CACHE / 'coach/stock-41/validation.json'):
        raise ValueError('Different stock transcript')
    if [len(stock[name]) for name in prior.SPLITS] != [16,60,16]:
        raise ValueError('Missing historical tests')
    return stock


def generate(name):
    from mlx_lm.tuner.utils import load_adapters
    verify()
    FOLDER.mkdir(exist_ok=True)
    stock = archived()
    model, tok = sft.load(41)
    if name == 'primary':
        if checkpoint() != ev.read(DATA / 'freeze.json')['adapter']:
            raise ValueError('Checkpoint changed')
        load_adapters(model, str(PRIMARY))
    model.eval()
    cases = ev.lines(OLD.ROOT / 'transfer.jsonl')
    # Each second turn uses the same generated opening. The direct control starts empty.
    OLD.flows(model, tok, cases, FOLDER, name)
    if name == 'primary':
        for split in prior.SPLITS:
            answers = []
            for row in stock[split]:
                if row['id'].endswith('.1'):
                    history = [lab.message('system', sft.SYSTEM)]
                history.append(lab.message('user',row['question']))
                reply = OLD.predict(model,tok,history)
                history.append(lab.message('assistant',reply['answer']))
                answers.append(dict(id=row['id'],question=row['question'],arm=row['arm'],**reply))
            sft.dump(FOLDER / (split+'.json'), answers)
            print('Finished',split,flush=True)


def grades():
    results = prior.known()
    for file in ('review.json','followup-review.json'):
        results.update(ev.read(OLD.ROOT / file)['decisions'])
    return results


def packet():
    models = {'stock':archived(), 'primary':{s:ev.read(FOLDER / (s+'.json')) for s in prior.SPLITS}}
    for name, rows in models.items():
        rows['flows'] = list(prior.flatten(ev.read(FOLDER / (name+'-flows.json'))).values())
    return models


def show(models):
    known = grades()
    for split in (*prior.SPLITS,'flows'):
        for case, choices in prior.earlier.cards(models, split).items():
            rows = [r for rs in models.values() for r in rs[split] if r['id']==case]
            new = [(k,a) for k,a in choices.items() if k not in known]
            if new:
                print(case, rows[0].get('question',''))
                for key,(answer,stop) in sorted(new):
                    print(key,answer.replace('\n',' '), '' if stop=='stop' else 'TRUNCATED')


def compare(models, decisions):
    known = grades()
    keys = {prior.tag(r) for obj in models.values() for group in obj.values() for r in group}
    if set(decisions) != keys-known.keys() or not all(decisions.values()):
        raise ValueError('Review missing or stale')
    grades_by_id = known | decisions
    summaries = {}
    for split in (*prior.SPLITS,'flows'):
        scores = {}
        for name, obj in models.items():
            rows = obj[split]
            if [r['id'] for r in rows] != [r['id'] for r in models['stock'][split]]:
                raise ValueError('Unpaired answers')
            passed = {r['id'] for r in rows if grades_by_id[prior.tag(r)] == 'pass'}
            if any(r['stop']!='stop' and r['id'] in passed for r in rows):
                raise ValueError('Incomplete response')
            if name == 'stock':
                before = passed
            scores[name] = dict(passed=len(passed), total=len(rows), gained=sorted(passed-before),
                                lost=sorted(before-passed))
            if split=='flows':
                for part in prior.PARTS:
                    scores[name][part] = sum(k.endswith('.'+part) for k in passed)
                scores[name]['complete'] = [k[:-8] for k in sorted(passed) if k.endswith('.opening')
                                             and all(k[:-8]+'.'+p in passed for p in ('a','b'))]
            else:
                scores[name]['by_task'] = {arm:sum(r['arm']==arm and r['id'] in passed for r in rows)
                                            for arm in sorted({r['arm'] for r in rows})}
        summaries[split] = scores
    return summaries


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('action',choices=['stock','primary','show','score'])
    action = p.parse_args().action
    if action in ('stock','primary'):
        generate(action)
    elif action == 'show':
        show(packet())
    else:
        data = packet()
        decisions = ev.read(DATA / 'transfer-review.json')
        result = compare(data,decisions)
        sft.dump(DATA / 'transfer.json',dict(checkpoint=checkpoint(), results=result, responses=data))
        print(json.dumps(result,indent=2))
