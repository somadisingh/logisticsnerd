"""Rescore full conversations on the exposed subsets of three existing panels."""
from collections import Counter
import re

from pre7_common import REPORT,WORK,FOLDER,TASKS,lab,ev,seal,prior
from pre7_eval import archive,subset,verified,check
from parcel6_score import compare,report,save_text

NAMES = dict(previous='Frozen 109',supervised='Supervised',extension='Pre7')
PANELS = dict(fresh='Recent 96',prior='Prior 72',everyday='Everyday 72')


def grade(suite,cases,rows,anchor,receipt):
    run = report(cases,rows,anchor,'pre7',receipt)
    deadlines = []
    approved_errors = []
    oracle = ev.read(prior.REPORT/'postgres.json')['answers'] if suite=='fresh' else {}
    for key,turns in rows.items():
        for j,(reply,grade) in enumerate(zip(turns,run['steps'][key],strict=True),1):
            tag = f'{key}/{j}'
            if grade=='incorrect' and reply.get('checked'):
                approved_errors.append(tag)
            if grade=='passed' and tag in oracle:
                expected = re.search(r'delivered (under|within) [\d.]+ hours of dispatch',oracle[tag])
                if expected and expected.group() not in reply['answer']:
                    deadlines.append(tag)
    run['wrong_checked_turns'] = approved_errors
    if oracle:
        run['deadline_mismatches'] = deadlines
        affected = {tag.split('/')[0] for tag in deadlines}
        run['strict_passed'] = sum(o=='passed' and k not in affected for k,o in run['outcomes'].items())
    return run


def controls(suite,cases):
    data,_,_ = archive(suite)
    result = {}
    for name in ('previous','supervised'):
        src = data['runs'][name]
        rows = {c['id']:src['responses'][c['id']] for c in cases}
        ref = {k:src['outcomes'][k] for k in rows}
        scored = grade(suite,cases,rows,ref,dict(archive=src['receipt']['calls']))
        if scored['outcomes']!=ref or any(scored['steps'][k]!=src['steps'][k] for k in rows):
            raise ValueError('Archived grades did not reproduce')
        result[name] = scored
    return result


def contrasts(cases,runs):
    results = {}
    new = runs['extension']
    for name in ('previous','supervised'):
        pair = compare(cases,runs[name],new,True)
        pair['net'] = len(pair['gains'])-len(pair['losses'])
        pair['turn_changes'] = Counter(f'{a} to {b}' for key,steps in new['steps'].items()
                                      for a,b in zip(runs[name]['steps'][key],steps,strict=True) if a!=b)
        pair['new_deadline_mismatches'] = sorted(set(new.get('deadline_mismatches',[]))-
                                                  set(runs[name].get('deadline_mismatches',[])))
        results[name] = pair
    return results


def score_suite(suite,lock):
    cases = ev.read(FOLDER/f'{suite}-keys.json')
    expected,scope,_ = subset(suite,lock['admitted'])
    if cases!=expected or scope!=lock['panels'][suite]['exposure']:
        raise ValueError('Unregistered panel')
    runs = controls(suite,cases)
    receipt,rows = verified(suite,lock)
    runs['extension'] = grade(suite,cases,rows,runs['supervised']['outcomes'],receipt)
    pairs = contrasts(cases,runs)
    slices = {}
    for task in lock['admitted']:
        members = [k for k,v in scope.items() if task in v]
        if members:
            slices[task] = dict(n=len(members),passed={m:sum(r['outcomes'][k]=='passed' for k in members)
                                                       for m,r in runs.items()})
    result = dict(cases=cases,runs=runs,against=pairs,exposure=slices,
                  lock=lab.sha(REPORT/'evaluation-lock.json'))
    seal(REPORT/f'{suite}.json',result)
    print('Verified scores',suite,{m:r['current'] for m,r in runs.items()},flush=True)
    return result


def decision(suites):
    flags = {}
    for s,result in suites.items():
        for m,pair in result['against'].items():
            issues = {k:pair[k] for k in ('losses','lost_turns','new_incorrect','new_wrong_turns',
                                         'new_deadline_mismatches') if pair[k]}
            if issues:
                flags[f'{s} vs {m}'] = issues
    delta = {s:r['against']['supervised']['net'] for s,r in suites.items()}
    supported = delta.get('fresh',0)>0 and any(d>0 for s,d in delta.items() if s!='fresh')
    return dict(improved_and_corroborated=supported,net_vs_supervised=delta,regressions=flags)


def ledger(suites):
    lines = ['# Pre7 paired changes','',
             'Each item lists the first different proposal. Both gains and regressions are included. '
             'Turn grades and complete answers for every evaluated chat are in the panel records.','']
    for s,d in suites.items():
        for m,p in d['against'].items():
            lines += [f"## {PANELS[s]} against {NAMES[m]}",'',
                      f"New incorrect turns {p['new_wrong_turns']}. Lost correct turns {p['lost_turns']}.",'']
            for key,v in p['changes'].items():
                first = v['first']
                lines.append(f"- **{key}** · {v['before']} → {v['after']} · turn {first.get('turn','–')} · "
                             f"{first.get('before',{})} → {first.get('after',{})}")
            lines.append('')
    return '\n'.join(lines)


def finish(suites,lock):
    verdict = decision(suites)
    if not suites:
        message = 'No projection passed the admission gates. No application tests were run.'
    elif verdict['improved_and_corroborated']:
        message = 'The combined candidate improved completion over supervision on the recent subset and at least one earlier subset.'
    else:
        message = 'The combined candidate did not demonstrate the required improvement over supervision across panels.'
    lines = ['# Pre7 supervised results','',message,
             'Preserve the previous checkpoints. This is an offline regression study. No model was promoted.','',
             '## Independent fits','',
             'Base and trained scores count exact decisions on grouped development data under gold prefixes. The '
             'live check uses complete constrained decoding on a fixed subset. Correctness can differ between these two measurements.','',
             '| Task | Train | Dev | Base | Trained | Rate | Pass | Improved seeds | Live base | Live trained | Included |',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    training = ev.read(REPORT/'training-lock.json')
    for t in TASKS:
        counts = training['data']['counts'][t]
        fit = ev.read(REPORT/f'{t}-fit.json')
        val = ev.read(REPORT/f'{t}-decoder.json')
        win = fit['grid'][0]
        lines.append(f"| [{t}]({t}-fit.json) | {counts['train']} | {counts['dev']} | {fit['base']['correct']} | "
                     f"{fit['trained']['correct']} | {win['rate']} | {win['epoch']} | {win['improved']}/3 | "
                     f"{val['base']['correct']}/{len(val['ids'])} | {val['trained']['correct']}/{len(val['ids'])} | "
                     f"{'yes' if t in lock['admitted'] else 'no'} |")
    lines += ['','## Admission checks','']
    for t in TASKS:
        fit = ev.read(REPORT/f'{t}-fit.json')
        val = ev.read(REPORT/f'{t}-decoder.json')
        a,b = fit['base'],fit['trained']
        lines.append(f"- **{t}** family accuracy {a['score']:.1%} → {b['score']:.1%}. "
                     f"Development guard errors {a['guard']['errors']} → {b['guard']['errors']} over {a['guard']['n']} checks. "
                     f"Live guard errors {val['base']['guard']['errors']} → {val['trained']['guard']['errors']} "
                     f"over {val['trained']['guard']['n']} checks. [Decoder records]({t}-decoder.json).")
    if suites:
        lines += ['','## Relevant application conversations','',
                  'Each panel label gives its original size. The denominator is the subset reaching at least one '
                  'admitted task in the archived supervised trace. All three arms use exactly those IDs. '
                  'Prior results were rescored on that subset. A chat passes only if all its turns pass.','',
                  '| Source panel | Model | Completed | Multi-turn | Incorrect | Withheld | Wrong checked turns |',
                  '|---|---|---:|---:|---:|---:|---:|']
        for s,d in suites.items():
            for m,r in d['runs'].items():
                c = r['current']
                lines.append(f"| [{PANELS[s]}]({s}.json) | {NAMES[m]} | {c.get('passed',0)}/{len(d['cases'])} | "
                             f"{r['multi'].get('passed',0)}/{sum(r['multi'].values())} | {c.get('incorrect',0)} | "
                             f"{c.get('withheld',0)} | {len(r['wrong_checked_turns'])} |")
        for s,d in suites.items():
            lines += ['',f'### {PANELS[s]}','']
            for m,p in d['against'].items():
                stats = p['statistics']
                lo,hi = stats['bootstrap_95_pp']
                lines += [f"Against {NAMES[m]}, pre7 gained {len(p['gains'])}, lost {len(p['losses'])}, net {p['net']:+d} chats. "
                          f"{len(p['new_incorrect'])} newly incorrect chats and {len(p['new_wrong_turns'])} newly incorrect turns. "
                          f"Paired change {stats['gain_pp']:+.1f} percentage points. Whole-family bootstrap interval "
                          f"{lo:+.1f} to {hi:+.1f} points. Sign-flip p = {stats['sign_flip_p']:.4f}.",'']
            if s=='fresh':
                lines += ['With explicit deadline operators required, '+', '.join(
                    f"{NAMES[m]} passed {r['strict_passed']}" for m,r in d['runs'].items())+'.','']
            info = d['runs']['extension']['receipt']
            lines += [f"Reused {info['sources'].get('recorded',0)} invariant structured calls. "
                      f"Live pre7 calls and median times in milliseconds were "+', '.join(
                       f"{t} {info['adapted_calls'][t]} at {v:.1f}" for t,v in info['live_ms'].items())+'.','']
            for t,slice_ in d['exposure'].items():
                lines.append(f"- {t} reached in {slice_['n']} chats. "+', '.join(
                    f"{NAMES[m]} passed {v}" for m,v in slice_['passed'].items())+'.')
        lines += ['', 'Task groups overlap. A group score does not isolate the causal effect of one component. '
                  'See [paired changes](changes.md) and [regression flags](results.json).']
    lines += ['', 'The source panels were previously examined. Family sensitivity intervals are descriptive and do not cover selection or training uncertainty. '
              'Live output selection and context spans can differ from the authored training inputs. '
              'Timing excludes any speed claims for replay-assisted runs. Human validation remains outstanding.','']
    save_text(REPORT/'changes.md',ledger(suites))
    save_text(REPORT/'results.md','\n'.join(lines))
    files = ['changes.md','results.md']+[s+'.json' for s in suites]
    seal(REPORT/'results.json',dict(lock=lab.sha(REPORT/'evaluation-lock.json'),admitted=lock['admitted'],
        verdict=verdict,reports={n:lab.sha(REPORT/n) for n in files}))
    print('Research evidence corroborated',verdict['improved_and_corroborated'],flush=True)


if __name__=='__main__':
    lock = check()
    finish({s:score_suite(s,lock) for s in lock['panels']},lock)
