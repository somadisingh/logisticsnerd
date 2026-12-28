"""Collect audited Phase 5 comparisons with training-order and initialization diagnostics."""
from collections import Counter
from statistics import median, mean
import json

from parcel16_eval import (BENCH, DATA, EXPANDED, FOLDER, MODES, ORIGINAL, PRIMARY, RUNS, SEEDS,
                           check_lock, ev, inputs, key_digest, prior, sft, training, verify_run)
from parcel16_stats import decompose, paired as family_test
from parcel_sft_score import summarize, detail, families, paired
from parcel16_model import replay


def grid(values,prefix='e'):
    matrix = [[values[f'{prefix}{i}_{j}'] for j in SEEDS] for i in SEEDS]
    return dict(matrix=matrix, **decompose(matrix))


def training_results():
    results = training('original') | training('expanded')
    if results!=ev.read(DATA/'grid.json'):
        raise ValueError('Grid changed')
    scores = {k:v['dev_passed'] for k,v in results.items()}
    return {name:grid(scores,name[0]) for name in ('original','expanded')}


def matched(indices,arms):
    """Compare only byte-identical MLX requests across all selected arms."""
    common = set.intersection(*(set(indices[k]) for k in arms))
    fields = ('coverage','rank','status')
    changes = {d:{k:indices[k][d] for k in arms} for d in sorted(common)
               if any(indices[k][d]!=indices[arms[0]][d] for k in arms[1:])}
    differing = {f:sum(len({x[f] for x in row.values()})>1 for row in changes.values()) for f in fields}
    counts = {k:{f:Counter(indices[k][d][f] for d in common) for f in fields} for k in arms}
    return dict(distinct={k:len(indices[k]) for k in arms}, common=len(common), counts=counts,
                differing=len(changes), by_field=differing, changes=changes)


def compare_fresh(cases):
    reports,indices = {},{}
    for mode in MODES:
        folder = FOLDER/('fresh-'+mode)
        rows,calls = prior.read_run(folder,replay_modes=(mode,) if replay('fresh',mode) else ())
        if mode=='stock':
            reference = {c['id']:BENCH['classify'](c,rows[c['id']],[]) for c in cases}
        report = summarize(cases,rows,reference)
        report.update(detail(cases,rows))
        report.update(families(cases,report))
        report['complete_pairs'] = sum(r['complete'] for r in report['branches'].values())
        report['multi'] = Counter(report['outcomes'][c['id']] for c in cases if len(c['turns'])>1)
        report['lost_turns'] = [] if mode=='stock' else [
            [k,i+1] for k,steps in report['steps'].items() for i,step in enumerate(steps)
            if step!='passed' and reports['stock']['steps'][k][i]=='passed']
        if not calls['recorded']:
            report['median_ms'] = median(r['ms'] for replies in rows.values() for r in replies)
        report['run'] = ev.read(folder/'verified.json')
        # Keep both full live transcripts and every response that differs on other arms.
        if mode in ('stock',PRIMARY):
            report['responses'] = rows
        else:
            report['changed'] = {k:v for k,v in rows.items() if
                [(s['answer'],s['proposals']) for s in v]!=[
                    (s['answer'],s['proposals']) for s in reports['stock']['responses'][k]]}
        index = {}
        for call in ev.lines(folder/'calls.jsonl'):
            if call['coverage'] and index.setdefault(call['digest'],call['decision'])!=call['decision']:
                raise ValueError('Non-repeatable coverage decisions')
        indices[mode],reports[mode] = index,report
        print(mode, report['current'], report['turns']['unsupported'], calls,flush=True)
    paired_controls = {i:paired(reports[f'o{i}_{i}']['outcomes'],reports[f'e{i}_{i}']['outcomes'])
                       for i in SEEDS}
    grids = {k:grid({m:reports[m]['current'].get(k,0) for m in EXPANDED})
             for k in ('passed','incorrect','withheld')}
    grids['unsupported_passes'] = grid({m:reports[m]['turns']['unsupported'].get('passed',0) for m in EXPANDED})
    stable = {group:sorted(set.intersection(*(set(reports[m][group]) for m in EXPANDED)))
              for group in ('gains','losses','new_incorrect')}
    changes = {c['id']:{m:reports[m]['outcomes'][c['id']] for m in MODES} for c in cases
               if len({reports[m]['outcomes'][c['id']] for m in EXPANDED})>1}
    return dict(cases=cases, runs=reports, primary_test=family_test(cases,reference,reports[PRIMARY]['outcomes']),
                paired_controls=paired_controls, variation=grids, stable=stable, unstable=changes,
                matched={k:matched(indices,v) for k,v in [('all',MODES),('expanded',EXPANDED),('original',ORIGINAL)]})


def compare_existing(batches,refs):
    results = {}
    for suite in ('application','regression'):
        folder = FOLDER/(suite+'-'+PRIMARY)
        rows,calls = prior.read_run(folder,replay_modes=(PRIMARY,) if replay(suite,PRIMARY) else ())
        before = refs[suite]
        result = summarize(batches[suite],rows,before)
        result['run'] = ev.read(folder/'verified.json')
        if suite=='application':
            result['responses'] = rows
            for group in ('live_new','live_professor'):
                keys = ev.read(prior.ARCHIVE)[group].keys()
                result[group] = paired({k:before[k] for k in keys},{k:result['outcomes'][k] for k in keys})
        else:
            result['changed'] = {k:rows[k] for k in before if result['outcomes'][k]!=before[k]}
        results[suite] = result
        print(suite,result['current'],len(result['gains']),len(result['losses']),calls)
    old = ev.read(prior.ARCHIVE)['browser']['current']
    new = prior.browser_score(FOLDER/('browser-'+PRIMARY))
    results['browser'] = dict(corrected=old, primary=new,
                              losses=sorted(set(new['failed'])-set(old['failed'])),
                              gains=sorted(set(old['failed'])-set(new['failed'])))
    return results


def analyze():
    lock = check_lock()
    batches,refs = inputs()
    if {name:key_digest(b) for name,b in batches.items()}!=lock['keys'] or key_digest(refs)!=lock['reference']:
        raise ValueError('Edited answer keys or comparison')
    for suite,mode in RUNS:
        if ev.read(FOLDER/(suite+'-'+mode)/'verified.json')!=verify_run(suite,mode):
            raise ValueError('Run changed')
    dev = training_results()
    fresh = compare_fresh(batches['fresh'])
    existing = compare_existing(batches,refs)
    return dict(dev=dev,fresh=fresh,**existing)


if __name__=='__main__':
    results = analyze()
    sft.dump(DATA/'comparison.json',results)
    print(json.dumps(results['fresh']['primary_test'],indent=2))
