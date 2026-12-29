"""Post-hoc, read-only diagnostics on the sealed Phase 6 recovery results.

Run from the project root with .venv/bin/python scripts/p6r_analysis.py.
No extra generation, tuning, or changes to the official grader.
"""
from collections import Counter
from itertools import combinations
import json
import re

from p6r_common import REPORT, MODES, ev, lab
from parcel16_data import Access, THROUGH, catalog, offer
from parcel5_daily_keys import plan_for
from logistics_persistence.semantics.planner import MEASURES, AGGREGATES


def expected_types(cases):
    # Score only numeric openings. Unsupported requests and follow-ups need
    # different policies, and some do not have an output call at all.
    names = catalog()
    lookup = {v:k for k,vals in names.items() for v in vals}
    types = {}
    for case in cases:
        step = case['checks'][0]
        if step['expected'] is None:
            continue
        plan = plan_for(step, lookup)
        outcomes = offer(case['turns'][0], names, Access(), THROUGH).outcomes()
        labels = {label for label, measures in outcomes.items() for key in measures
                  for metric, _, target in [MEASURES[key]]
                  if metric == plan.metric and (metric not in AGGREGATES or target == plan.target)}
        if len(labels)!=1:
            raise ValueError('No unique catalog output for '+case['id'])
        types[case['id']] = labels.pop()
    return types


def opening(run, key):
    outputs = [item['output'] for item in run['responses'][key][0]['proposals'] if 'output' in item]
    if len(outputs)!=1:
        raise ValueError('Unexpected output count for '+key)
    return outputs[0]


def arm(run, labels, reference):
    results = run['outcomes']
    first = {key:steps[0] for key,steps in run['steps'].items()}
    misroutes = {key:[label,opening(run,key)] for key,label in labels.items() if opening(run,key)!=label}
    blocked = [key for key in labels if key not in misroutes and first[key]!='passed']
    deadlines, other = [], []
    incorrect = {}
    for key,replies in run['responses'].items():
        for j,(grade,t) in enumerate(zip(run['steps'][key],replies,strict=True),1):
            tag = f'{key}/{j}'
            if grade=='incorrect':
                incorrect[tag] = dict(checked=t.get('checked'),
                                      verdict=t['proposals'][-1].get('verdict'),observed=t['answer'],reference=reference.get(tag))
            if grade!='passed' or tag not in reference or reference[tag]==t['answer']:
                continue
            if re.sub(r'delivered under (\d+) hours of dispatch',r'delivered within \1 hours of dispatch',
                      t['answer'])==reference[tag]:
                deadlines.append(tag)
            else:
                other.append(tag)
    stricter = {tag.split('/')[0] for tag in deadlines if results[tag.split('/')[0]]=='passed'}
    return dict(numeric_openings=len(labels),correct_type=len(labels)-len(misroutes),misroutes=misroutes,
                correct_type_failed_opening=Counter(first[key] for key in blocked),
                passing_numeric_openings=sum(first[key]=='passed' for key in labels),
                failed_after_passing_opening=sum(first[key]=='passed' and outcome!='passed'
                                                 for key,outcome in results.items()),
                passed_turns=sum(v=='passed' for group in run['steps'].values() for v in group),
                incorrect_turns=incorrect,deadline_mismatch=deadlines,other_nonverbatim=other,
                stricter_pass_count=sum(v=='passed' for v in results.values())-len(stricter))


def contrast(a,b,labels):
    keys = a['outcomes'].keys()
    changes = {key for key in keys if (a['outcomes'][key]=='passed')!=(b['outcomes'][key]=='passed')}
    fixed = [key for key,label in labels.items() if opening(a,key)!=label and opening(b,key)==label]
    changed_replies = [key for key in keys if [t['answer'] for t in a['responses'][key]]!=
                                               [t['answer'] for t in b['responses'][key]]]
    return dict(changed_passes=sorted(changes),different_transcripts=changed_replies,
                numeric_opening_type_fixed=fixed,
                fixed_type_first_grade=Counter(b['steps'][i][0] for i in fixed),
                fixed_type_chat_grade=Counter(b['outcomes'][i] for i in fixed),
                pass_changes_by_turn=[f'{key}/{j}' for key in keys
                    for j,(x,y) in enumerate(zip(a['steps'][key],b['steps'][key],strict=True),1)
                    if (x=='passed')!=(y=='passed')],
                transitions=Counter(f'{x} to {y}' for key in keys
                    for x,y in zip(a['steps'][key],b['steps'][key],strict=True) if x!=y))


def matched_epochs(rows):
    """Paired validation trajectories, never used to choose new finalists."""
    output = []
    for rate in sorted({r['rate'] for r in rows}):
        methods = {r['method']:r['curve'] for r in rows if r['rate']==rate}
        for a,b in zip(methods['supervised'],methods['anchored'],strict=True):
            if a['epoch']!=b['epoch']:
                raise ValueError('Unpaired passes')
            output.append(dict(rate=rate,epoch=a['epoch'],anchored_minus_supervised={
                key:round(b[key]-a[key],8) for key in ('correct','utility','nll','rms_delta','pair_wins')}))
    return output


def analyze():
    results = ev.read(REPORT/'results.json')
    lock = ev.read(REPORT/'evaluation-lock.json')
    if (lab.sha(REPORT/'evaluation-lock.json')!=results['lock'] or
        any(lab.sha(REPORT/path)!=h for path,h in results['reports'].items()) or
        lab.sha(REPORT/'postgres.json')!=lock['sources'][str((REPORT/'postgres.json').relative_to(lab.ROOT))]):
        raise ValueError('Changed sealed results')
    fresh = ev.read(REPORT/'fresh.json')
    labels = expected_types(fresh['cases'])
    reference = ev.read(REPORT/'postgres.json')['answers']
    runs = fresh['runs']
    return dict(matched_epochs=matched_epochs(ev.read(REPORT/'learning.json')['stats']),
                source=results['reports']['fresh.json'],arms={m:arm(r,labels,reference) for m,r in runs.items()},
                comparisons={b+'_vs_'+a:contrast(runs[a],runs[b],labels) for a,b in combinations(MODES,2)})


if __name__=='__main__':
    print(json.dumps(analyze(),indent=2,ensure_ascii=False))
