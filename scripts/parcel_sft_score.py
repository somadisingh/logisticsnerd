"""Paired comparison against corrected Phase 3.3. No MLX or application imports."""
from collections import Counter, defaultdict
from statistics import median

from parcel_sft_eval import (BENCH, DATA, FOLDER, ARCHIVE, browser_score, check_lock,
                             digest, ev, lab, read_run, sft, suites)


def paired(reference, outcomes):
    if reference.keys() != outcomes.keys():
        raise ValueError('Mismatched case IDs')
    return dict(reference=Counter(reference.values()), current=Counter(outcomes.values()),
                gains=sorted(k for k,v in outcomes.items() if v=='passed' and reference[k]!='passed'),
                losses=sorted(k for k,v in outcomes.items() if v!='passed' and reference[k]=='passed'),
                new_incorrect=sorted(k for k,v in outcomes.items() if v=='incorrect' and reference[k]!='incorrect'))


def summarize(cases, rows, before):
    results = BENCH['summarize'](cases, rows, before, ev.read(BENCH['CONTROL']))
    if 'error' in results['current']:
        raise ValueError('Incomplete model run')
    outcomes = results['outcomes']
    controls = defaultdict(Counter)
    for case in cases:
        if 'control' in case:
            controls[case['control']][outcomes[case['id']]] += 1
    return dict(**paired(before, outcomes), controls=controls, audit=results['audit'], outcomes=outcomes)


def properties(cases, rows):
    # These identities describe the two authored probe families only. The model
    # never receives a property, equation, group ID or expected value.
    results = {}
    for family, names in [('mass',('total','above','equivalent','below_equal','above_equal','equal')),
                          ('two-party',('total','late','on_time','short','equivalent','long'))]:
        subset = [r for r in cases if r['family']==family]
        values = {}
        for label, case in zip(names, subset, strict=True):
            reply = rows[case['id']][0]
            values[label] = None
            if BENCH['CHECK']['analytics'](reply):
                lines = reply['answer'].replace(',','').splitlines()
                if len(lines)>1 and lines[1].isdigit():
                    values[label] = int(lines[1])
        equations = [
            ('unit equivalence',['above','equivalent'],lambda a,b:a==b),
            ('partition',['total','above','below_equal'],lambda n,a,b:n==a+b),
            ('boundary',['above','equal','above_equal'],lambda a,b,c:a+b==c),
            ('subset',['total','above_equal','above'],lambda a,b,c:a>=b>=c)
        ] if family=='mass' else [
            ('status partition',['total','late','on_time'],lambda n,a,b:n==a+b),
            ('time partition',['total','short','long'],lambda n,a,b:n==a+b),
            ('time equivalence',['short','equivalent'],lambda a,b:a==b)
        ]
        for name, labels, fn in equations:
            inputs = [values[k] for k in labels]
            results[name] = None if None in inputs else fn(*inputs)
    return results


def detail(cases, rows):
    turns = defaultdict(Counter)
    per_case = {}
    for case in cases:
        key = case['id']
        per_case[key] = []
        for i, reply in enumerate(rows[key]):
            if 'control' in case:
                outcome = BENCH['classify'](case,[reply],[])
                kind = case['control']
            else:
                step = case['checks'][i]
                outcome = BENCH['trajectory']({'checks':[step]},[reply])
                kind = ('numeric' if step['expected'] is not None else
                        'clarification' if step.get('missing') else 'unsupported')
            turns[kind][outcome] += 1
            turns['continuation' if i else 'opening'][outcome] += 1
            per_case[key].append(outcome)
    return dict(turns=turns, steps=per_case, properties=properties(cases,rows))


def families(cases, report):
    members = defaultdict(list)
    for case in cases:
        members[case['family']].append(case['id'])
    totals = {}
    branches = {}
    for group, keys in members.items():
        totals[group] = Counter(report['outcomes'][k] for k in keys)
        # A paired family has two branches starting with the same missing-input
        # question, plus a separate direct control. Count the common opening once.
        if len(keys) == 3:
            x,y,z = [report['steps'][k] for k in keys]
            if len(x)!=2 or len(y)!=2 or len(z)!=1:
                raise ValueError('Invalid paired family')
            branches[group] = dict(opening=x[0]=='passed' and y[0]=='passed',
                                   continuations=[x[1]=='passed',y[1]=='passed'],
                                   direct=z[0]=='passed',complete=set(x+y)=={'passed'})
    return dict(families=totals, branches=branches)


def audit_calls(folder, rows):
    """Compare the MLX log to the actual middleware decisions in order."""
    log = ev.lines(folder/'calls.jsonl')
    proposed = [p for replies in rows.values() for reply in replies for p in reply['proposals']]
    actual = [r['decision'] for r in log if 'decision' in r]
    if actual != proposed:
        raise ValueError('Different middleware and model decisions in ' + folder.name)
    return dict(coverage=sum(r['coverage'] for r in log), structured=len(actual),
                other=len(log) - len(actual))


def analyze():
    lock = check_lock()
    batches, references = suites()
    if {name:digest(batch) for name,batch in batches.items()} != lock['keys']:
        raise ValueError('Changed case keys')
    data = dict(freeze=lock, fresh={}, comparisons={})
    baseline = None
    for name in ('stock','primary','seed73','seed109'):
        folder = FOLDER / ('fresh-'+name)
        rows, calls = read_run(folder)
        cases = batches['fresh']
        if baseline is None:
            baseline = {c['id']:BENCH['classify'](c,rows[c['id']],[]) for c in cases}
        result = summarize(cases,rows,baseline)
        result.update(detail(cases,rows))
        result.update(families(cases,result))
        if not calls['recorded']:
            latency = [r['ms'] for replies in rows.values() for r in replies]
            result['median_ms'] = median(latency)
        if name != 'stock':
            previous = data['fresh']['stock']['steps']
            result['lost_turns'] = [[k,i+1] for k, steps in result['steps'].items()
                                    for i,v in enumerate(steps) if v!='passed' and previous[k][i]=='passed']
        result.update(calls=calls, log=lab.sha(folder/'run.log'), decisions=lab.sha(folder/'calls.jsonl'),
                      provenance=audit_calls(folder, rows))
        data['fresh'][name] = result
        print(name,result['current'],result['gains'],result['losses'],calls)
        # Include every response and the executed/verified selections, without signed tokens.
        result['responses'] = rows
    data['cases'] = batches['fresh']
    for suite, mode in [('regression','replay'),('application','primary')]:
        folder = FOLDER / (suite+'-'+mode)
        rows, calls = read_run(folder)
        cases, before = batches[suite], references[suite]
        result = summarize(cases,rows,before)
        result.update(calls=calls, log=lab.sha(folder/'run.log'), decisions=lab.sha(folder/'calls.jsonl'),
                      provenance=audit_calls(folder, rows))
        if suite=='application':
            result['responses'] = rows
            for group in ('live_new','live_professor'):
                keys = ev.read(ARCHIVE)[group].keys()
                result[group] = paired({k:before[k] for k in keys},{k:result['outcomes'][k] for k in keys})
        else:
            result['changed'] = {k:rows[k] for k in before if result['outcomes'][k]!=before[k]}
        data['comparisons'][suite] = result
        print(suite, result['current'],len(result['gains']),len(result['losses']),calls)
    old = ev.read(ARCHIVE)['browser']['current']
    new = browser_score(FOLDER/'browser-primary')
    data['browser'] = dict(corrected=old,primary=new,
                           losses=sorted(set(new['failed'])-set(old['failed'])),
                           gains=sorted(set(old['failed'])-set(new['failed'])))
    return data


if __name__=='__main__':
    result = analyze()
    sft.dump(DATA/'comparison.json',result)
