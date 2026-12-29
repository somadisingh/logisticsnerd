"""Post-hoc exploration of sealed pre7 traces. No fitting, selection or new generation."""
from collections import Counter, defaultdict
from statistics import median,mean
import json
import sys

from pre7_fit import Dataset, np
from pre7_common import REPORT, WORK, TASKS, FOLDER, ev, lab
from parcel16_stats import paired


def relation(t):
    steps = t['proposals']
    return next((p['relation'] for i,p in enumerate(steps)
                 if i and 'relation' in p and 'focus' in steps[i-1]), None)


def outcomes(suites):
    models = ('previous','supervised','extension')
    cases, groups = [], {}
    for s,d in suites.items():
        for c in d['cases']:
            cases.append({'id':c['id'],'family':s+'/'+c['family']})
            groups[c['id']] = s
    if len(groups)!=len(cases):
        raise ValueError('Overlapping IDs')
    records,grades,summary = {},{},{}
    for m in models:
        records[m] = {k:r for d in suites.values() for k,r in d['runs'][m]['responses'].items()}
        grades[m] = {k:g for d in suites.values() for k,g in d['runs'][m]['outcomes'].items()}
        steps = [v for d in suites.values() for v in d['runs'][m]['steps'].values()]
        calls = [relation(t) for r in records[m].values() for t in r if relation(t)]
        summary[m] = dict(chats=Counter(grades[m].values()),opening=Counter(r[0] for r in steps),
            followups=Counter(y for r in steps for y in r[1:]),review=Counter(calls),
            correct_opening_failed_later=sum(r[0]=='passed' and any(x!='passed' for x in r) for r in steps))
    endings = Counter()
    for panel in suites.values():
        candidate = panel['runs']['extension']
        for k,turns in candidate['steps'].items():
            for i,grade in enumerate(turns):
                if i and grade=='withheld':
                    last = candidate['responses'][k][i]['proposals'][-1]
                    field = 'coverage' if 'coverage' in last else next(iter(last))
                    endings[field+' = '+str(last[field])] += 1
    contrasts = {}
    for m in models[:2]:
        transitions = defaultdict(list)
        for k,v in grades['extension'].items():
            if v!=grades[m][k]:
                transitions[grades[m][k]+' to '+v].append(k)
        contrasts[m] = dict(transitions=transitions,statistics=paired(cases,grades[m],grades['extension']))
    switches = []
    for k in groups:
        before,after = records['supervised'][k],records['extension'][k]
        for i,(a,b) in enumerate(zip(before,after,strict=True)):
            if a['proposals']==b['proposals']:
                continue
            if not relation(a) or relation(a)==relation(b):
                raise ValueError('Non-relation change')
            d = suites[groups[k]]['runs']
            switches.append(dict(id=k,turn=i+1,before=relation(a),after=relation(b),
                changed_answer=a['answer']!=b['answer'],last_step=b['proposals'][-1],
                old_grade=d['supervised']['steps'][k][i],new_grade=d['extension']['steps'][k][i]))
    live = {}
    for s,d in suites.items():
        path = FOLDER/(s+'-extension')/'calls.jsonl'
        if lab.sha(path)!=d['runs']['extension']['receipt']['calls']:
            raise ValueError('Altered call trace')
        calls = ev.lines(path)
        if any(c['source']!='adapted' for c in calls if c['stage']=='relation'):
            raise ValueError('Inactive review')
        live[s] = dict(all_calls=len(calls),replay=sum(c['source']=='recorded' for c in calls),
                       relation_ms=[c['ns']/1e6 for c in calls if c['stage']=='relation'])
    return dict(models=summary,contrasts=contrasts,changes=switches,live=live,
                withheld_followup_last_decisions=endings,
                median_relation_ms=median(t for d in live.values() for t in d['relation_ms']))


def diagnostics(task):
    d = Dataset(task)
    fit = ev.read(REPORT/(task+'-fit.json'))
    trace = ev.read(WORK/(task+'-trace.json'))
    file = WORK/(task+'-model.npz')
    if (lab.sha(file)!=fit['model'] or lab.sha(WORK/(task+'-trace.json'))!=fit['trace']
            or lab.sha(REPORT/(task+'-features.json'))!=fit['features']):
        raise ValueError('Fit input changed')
    selected = fit['grid'][0]
    chosen = [r['epochs'][selected['epoch']-1] for r in trace if r['rate']==selected['rate']]
    weights = np.load(file)['weights']
    avg = np.mean([np.load(WORK/'epochs'/c['path'])['weights'] for c in chosen],axis=0)
    if not np.array_equal(weights,avg):
        raise ValueError('Submitted projection changed')
    matrix = {}
    if task in ('relation','verify'):
        field = 'relation' if task=='relation' else 'verdict'
        for i in d.splits['train']:
            assert len(d.nodes[i])==1
            name = d.rows[i]['target'][field]
            token = d.y[d.nodes[i][0]]
            assert matrix.setdefault(token,name)==name
    if task=='plan':
        stop = {int(d.y[d.nodes[i][0]]) for i in d.splits['train'] if d.rows[i]['target']['measure']=='unsupported'}
        if len(stop)!=1:
            raise ValueError('Ambiguous unsupported tokens')
    by_model = {}
    for key,w in [('base',np.zeros_like(weights)),('trained',weights)]:
        idx = d.dev
        pred = np.where(d.mask[idx],d.z[idx]+d.x[idx]@w,-np.inf).argmax(axis=1)
        group = defaultdict(Counter)
        family = defaultdict(Counter)
        conf = defaultdict(Counter)
        per_input = defaultdict(list)
        profile = defaultdict(Counter)
        valid_plan_profile = Counter()
        for i in d.splits['dev']:
            r = d.rows[i]
            mask = d.owner[idx]==i
            hit = bool(np.all(pred[mask]==d.y[idx][mask]))
            label = r['target'].get('measure','')
            if task=='plan':
                label = 'unsupported' if label=='unsupported' else 'supported'
                if label=='supported':
                    first = int(pred[mask][0])
                    valid_plan_profile['unsupported' if first in stop else 'exact' if hit else 'wrong_plan']+=1
            elif task=='duration':
                label = 'mixed' if len(set(r['target'].values()))>1 else next(iter(r['target'].values()))
            else:
                label = r['target'][field]
                actual = matrix.get(pred[mask][0],'other')
                conf[label][actual]+=1
                if task=='verify':
                    profile[r['family']]['valid' if label=='correct' else 'faulty']+=1
                    if label=='correct' and actual!='correct':
                        profile[r['family']]['false_alarm']+=1
                    if label!='correct' and actual=='correct':
                        profile[r['family']]['missed_fault']+=1
                    per_input[json.loads(r['user'])['question']].append((label,actual))
            bucket = 'correct' if hit else 'wrong'
            group[label][bucket]+=1
            family[r['family']][bucket]+=1
        if sum(v['correct'] for v in group.values())!=fit[key]['correct']:
            raise ValueError('Development score changed')
        matched = Counter()
        for pair in per_input.values():
            assert len(pair)==2 and sum(y=='correct' for y,p in pair)==1
            matched['both_exact']+=int(all(y==p for y,p in pair))
            matched['both_binary']+=int(all((y=='correct')==(p=='correct') for y,p in pair))
            matched['pairs']+=1
        by_model[key]=dict(confusion=conf,by_label=group,by_family=family,paired=matched,
                           verifier_profile=profile,supported_plans=valid_plan_profile)
    shifts = Counter()
    for f,v in by_model['trained']['by_family'].items():
        delta = v['correct']-by_model['base']['by_family'][f]['correct']
        shifts['better' if delta>0 else 'worse' if delta<0 else 'unchanged']+=1
    stability = []
    for rate in sorted(set(r['rate'] for r in trace)):
        rs = [r for r in trace if r['rate']==rate]
        for epoch in (1,2,4,8):
            snaps = [r['epochs'][epoch-1] for r in rs]
            stability.append(dict(rate=rate,epoch=epoch,correct=mean(s['correct'] for s in snaps),
                                  guard_errors=mean(s['guard']['errors'] for s in snaps),
                                  development_nll=mean(s['nll'] for s in snaps),
                                  training_loss=mean(s['train'] for s in snaps)))
    return dict(summary=by_model, family_changes=shifts,checkpoints=stability, selected_seed_hits=[c['correct'] for c in chosen],
        selected_seed_guard_errors=[c['guard']['errors'] for c in chosen],updates=sum(len(r['steps']) for r in trace))


def analyze():
    result = ev.read(REPORT/'results.json')
    lock = ev.read(REPORT/'evaluation-lock.json')
    if (lab.sha(REPORT/'evaluation-lock.json')!=result['lock'] or
        any(lab.sha(REPORT/name)!=value for name,value in result['reports'].items()) or
        any(lab.sha(lab.ROOT/name)!=value for name,value in lock['sources'].items())):
        raise ValueError('Changed run')
    suites = {s:ev.read(REPORT/f'{s}.json') for s in lock['panels']}
    return dict(source=lab.sha(REPORT/'results.json'),application=outcomes(suites),
                tasks={task:diagnostics(task) for task in TASKS})


if __name__=='__main__':
    json.dump(analyze(),sys.stdout,ensure_ascii=False,indent=2,allow_nan=False)
    print()
