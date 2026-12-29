"""Paired application grades, failure ledger and prespecified research decision."""
from collections import Counter
from statistics import mean, median, correlation, pstdev

from p6r_common import WORK, FOLDER, REPORT, MODES, CANDIDATES, METHODS, RATES, SEEDS, ev, lab, seal
from p6r_eval import SUITES, BENCH, verified, historical, check, old
from parcel6_score import compare, report, save_text

NAMES = dict(previous='Frozen 109', supervised='Chosen only', preference='Preference')
COMPARISONS = [('previous','preference'),('supervised','preference'),('previous','supervised')]


def score_suite(suite, lock):
    cases = ev.read(FOLDER/f'{suite}-keys.json')
    if suite=='fresh':
        receipt, rows = verified(suite,'previous',lock)
        ref = {c['id']:BENCH['classify'](c,rows[c['id']],[]) for c in cases}
    else:
        receipt, rows, _ = historical(suite)
        if any(receipt[k]!=lock['panels'][suite][k] for k in ('calls','log')):
            raise ValueError('Changed baseline')
        source = 'fresh' if suite=='prior' else suite
        ref = ev.read(old.REPORT/f'{source}.json')['runs']['previous']['outcomes']
    label = 'recovery' if suite=='fresh' else suite
    runs = dict(previous=report(cases,rows,ref,label,receipt))
    if runs['previous']['outcomes']!=ref:
        raise ValueError('Reference grades changed')
    for mode in CANDIDATES:
        receipt, rows = verified(suite,mode,lock)
        runs[mode] = report(cases,rows,ref,label,receipt)
    if suite=='fresh':
        from p6r_panel import invariants
        oracle = ev.read(REPORT/'postgres.json')['answers']
        for r in runs.values():
            r['invariants'] = invariants(cases,r['responses'],BENCH)
            r['nonverbatim_numeric_passes'] = [
                name for key, replies in r['responses'].items() for i, reply in enumerate(replies,1)
                if (name:=f'{key}/{i}') in oracle and r['steps'][key][i-1]=='passed'
                and reply['answer']!=oracle[name]]
    pairs = {}
    for a,b in COMPARISONS:
        pair = compare(cases,runs[a],runs[b],suite=='fresh')
        pair['net'] = len(pair['gains'])-len(pair['losses'])
        pair['new_control_failures'] = [c['id'] for c in cases if c.get('control') and c['id'] in pair['losses']]
        pair['first_change'] = Counter('/'.join(v['first']['fields']) for v in pair['changes'].values())
        if suite=='fresh':
            deltas = pair['statistics']['family_deltas']
            pair['winning_families'] = sum(v>0 for v in deltas.values())
            pair['losing_families'] = sum(v<0 for v in deltas.values())
            pair['worst_leave_one_out_net'] = pair['net']-max(deltas.values())
        pairs[b+'_vs_'+a] = pair
    result = dict(lock=lab.sha(REPORT/'evaluation-lock.json'),cases=cases,runs=runs,comparisons=pairs)
    seal(REPORT/f'{suite}.json',result)
    print(suite, {m:r['current'] for m,r in runs.items()},flush=True)
    return result


def learning():
    selection = ev.read(REPORT/'selection.json')
    trace = ev.read(WORK/'trace.json')
    decoder = ev.read(REPORT/'decoder.json')
    ref = trace['previous']
    winners = {}
    for arm in CANDIDATES:
        choice = selection[arm]
        runs = [r for r in trace['runs'] if (r['method'],r['rate'])==(choice['method'],choice['rate'])]
        seeds = {str(r['seed']):r['epochs'][choice['epoch']-1]['utility'] for r in runs}
        winners[arm] = dict(seeds=seeds, improved=sum(v>ref['utility']+1e-12 for v in seeds.values()))
    stats = []
    for method in METHODS:
        for rate in RATES:
            runs = [r for r in trace['runs'] if (r['method'],r['rate'])==(method,rate)]
            epochs = list(zip(*(r['epochs'] for r in runs),strict=True))
            curve = [{k:mean(s[k] for s in group) for k in
                      ('epoch','loss','nll','correct','utility','pair_wins','risky','false_block','rms_delta')}
                     for group in epochs]
            losses = [s['loss'] for s in curve]
            metrics = {}
            for k in ('correct','utility','nll'):
                values = [s[k] for s in curve]
                metrics[k] = correlation(losses,values) if pstdev(values) and pstdev(losses) else None
            steps = [s for r in runs for s in r['steps']]
            stats.append(dict(method=method,rate=rate,curve=curve,correlation=metrics,
                   initial=trace['initial'][method],clipped=sum(s['grad']>10 for s in steps),
                   peak_gradient=max(s['grad'] for s in steps),median_update=median(s['update'] for s in steps),
                   increases=sum(b>a for a,b in zip(losses,losses[1:])),
                   mixed_batch_increases=sum(b['loss']>a['loss'] for r in runs
                                             for a,b in zip(r['steps'],r['steps'][1:])),
                   peak_correct=max(x['correct'] for x in curve)))
    result = dict(winners=winners,stats=stats)
    seal(REPORT/'learning.json',result)
    lines = ['# Loss and development performance','',
        'The 24 fits share the same 540 training items and 135 development items. Each run takes 240 '
        'Adam updates. Comparing absolute losses across objectives would conflate different quantities. '
        'Within each row, full training loss includes the regularizer. Batch increases count adjacent '
        'updates on different examples. Full increases count consecutive ends of passes on the same examples. '
        'Pearson correlations use 12 pass means across shuffles. The observations are dependent. '
        'The correlations describe trajectories and cannot establish a causal link with whole conversations.','',
        '| Objective | Rate | Initial loss | Final loss | Batch increases / 717 | Full increases / 11 | Clipped / 720 | Best dev correct | Last dev correct | Loss vs correct | Loss vs utility |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    def number(v):
        return 'constant' if v is None else f'{v:.3f}'
    for s in stats:
        last = s['curve'][-1]
        lines.append(f"| {s['method']} | {s['rate']} | {s['initial']:.4f} | {last['loss']:.4f} | "
                     f"{s['mixed_batch_increases']} | {s['increases']} | {s['clipped']} | "
                     f"{s['peak_correct']:.1f} | {last['correct']:.1f} | {number(s['correlation']['correct'])} | "
                     f"{number(s['correlation']['utility'])} |")
    lines += ['', '## Fixed submissions','',
              '| Model | Objective | Rate | Pass | Better seeds | Correct / 135 | Wrong report | False block | NLL | Utility | Greedy correct / 27 | Proxy agrees / 27 |',
              '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for m in MODES:
        c = selection[m]
        v = c.get('ensemble', c)
        lines.append(f"| {NAMES[m]} | {c.get('method','base')} | {c.get('rate','–')} | {c.get('epoch','–')} | "
              f"{winners.get(m,{}).get('improved','–')} | {v['correct']} | {v['risky']} | {v['false_block']} | "
              f"{v['nll']:.3f} | {v['utility']:.3f} | {decoder[m]['correct']} | {decoder[m]['agreement']} |")
    lines += ['', 'Wrong report means routing a help or unsupported request into analytics. False block means routing a report into either of those categories. '
              'The same 27 development prompts were decoded with frozen weights and a zero update. They matched exactly. '
              'This is a local decision probe. A correct output label can still lead to an incorrect or withheld answer.','',
              'The [grid](selection.json) contains all 40 selectable settings across three seeds. '
              'The [per-pass metrics](learning.json) include margin, gradient and update diagnostics. '
              'Model selection only used development families. [The earlier coverage study](../parcel-phase6/README.md) '
              'used 522 pairs in one pass of 87 batches. It measured a different decision.','']
    save_text(REPORT/'learning.md','\n'.join(lines))
    return result


def decision(suites, browser, fit):
    pairs = suites['fresh']['comparisons']
    gates = {}
    for base in ('previous','supervised'):
        p = pairs['preference_vs_'+base]
        gates['three_more_vs_'+base] = p['net']>=3
        gates['two_families_vs_'+base] = p['winning_families']>=2
    gates['two_seeds'] = fit['winners']['preference']['improved']>=2
    issues = {}
    for m in CANDIDATES:
        flags = {}
        for name,suite in suites.items():
            p = suite['comparisons'][m+'_vs_previous']
            flags[name] = {k:p[k] for k in ('losses','lost_turns','new_incorrect','new_wrong_turns',
                                            'new_control_failures') if p.get(k)}
        flags['browser'] = list((Counter(browser[m]['failed'])-Counter(browser['previous']['failed'])).elements())
        issues[m] = {k:v for k,v in flags.items() if v}
    # Conservatively flag every new incorrect calculation and control failure for review.
    gates['no_new_error_flags'] = not any(
        any(item.get(k) for k in ('new_incorrect','new_wrong_turns','new_control_failures'))
        for name,item in issues['preference'].items() if name!='browser')
    return dict(gates=gates, issues=issues, continue_research=all(gates.values()))


def transcripts(suite):
    lines = ['# New conversation transcripts','',
             'Identical answers with identical step grades are grouped. Numerical reference values come from the frozen database.','']
    oracle = ev.read(REPORT/'postgres.json')['answers']
    for c in suite['cases']:
        key = c['id']
        lines += [f"## {key} · {c['family']}",'',
                  ' · '.join(f"{NAMES[m]} **{r['outcomes'][key]}**" for m,r in suite['runs'].items()),'']
        for i,(q,step) in enumerate(zip(c['turns'],c['checks'],strict=True)):
            lines += [f'**{i+1}.** {q}','']
            if step['expected'] is None:
                lines += [f"Ask for {step['missing']}." if step.get('missing') else 'Withhold the unsupported calculation.','']
            else:
                lines += ['**PostgreSQL**','','~~~text',oracle[f'{key}/{i+1}'],'~~~','']
            groups = {}
            for m,r in suite['runs'].items():
                reply = r['responses'][key][i]
                output = next((v['output'] for v in reply['proposals'] if 'output' in v),'no output call')
                groups.setdefault((r['steps'][key][i],output,reply['answer']),[]).append(NAMES[m])
            for (grade,label,text),names in groups.items():
                lines += [f"**{', '.join(names)}** · {grade} · {label}",'','~~~text',text,'~~~','']
    return '\n'.join(lines)


def narrative(suites,browser,verdict):
    chosen = ev.read(REPORT/'selection.json')
    pref = chosen['preference']
    lines = ['# Phase 6 recovery decision','',
        ('**Continue only to an independent replication.** The prespecified research thresholds were met.'
         if verdict['continue_research'] else
         '**End this Phase 6 intervention and move to Phase 7 with frozen 109.** The preference candidate missed the research threshold.'),
        'Keep 109 as the default. Independent human review is outstanding. No candidate was deployed.','',
        f"The development winner used **{pref['method']}** at {pref['rate']} for {pref['epoch']} passes. "
        'The same 540 inputs trained the chosen-only comparator. Both average three shuffled fits. '
        'Only the output projection changed. Inventory, validation and analytics were frozen.','',
        '## Complete conversations','',
        '| Panel | Model | Passed | Multi-turn | Withheld | Incorrect | Gained | Lost | Newly incorrect |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    ledger = ['# Paired changes against 109','',
              'Every changed conversation grade is listed along with the first different model submission. '
              'A change on one turn can propagate to later turns. The JSON reports also contain changed decisions with identical grades.','']
    for name,suite in suites.items():
        for m,r in suite['runs'].items():
            count = r['current']
            lines.append(f"| [{name}]({name}.json) | {NAMES[m]} | {count.get('passed',0)}/{sum(count.values())} | "
              f"{r['multi'].get('passed',0)}/{sum(r['multi'].values())} | {count.get('withheld',0)} | "
              f"{count.get('incorrect',0)} | {len(r['gains'])} | {len(r['losses'])} | {len(r['new_incorrect'])} |")
            if m=='previous':
                continue
            p = suite['comparisons'][m+'_vs_previous']
            ledger += [f"## {name} · {NAMES[m]}",'', f"{len(p['changes'])} changed grades or proposals. "
                       f"Lost turns {p.get('lost_turns','not separately keyed')}. New incorrect turns "
                       f"{p.get('new_wrong_turns','not separately keyed')}.",'']
            for key,c in p['changes'].items():
                if c['before']==c['after']:
                    continue
                first = c['first']
                ledger += [f"- **{key}** {c['before']} → {c['after']} · turn {first.get('turn','–')} · "
                           f"{first.get('before',{})} → {first.get('after',{})}"]
            ledger.append('')
    save_text(REPORT/'changes.md','\n'.join(ledger))
    lines += ['', 'The primary panel is fresh. Other rows retest previously inspected conversations. '
              'Gains and losses use frozen 109. Corrected Phase 3.3 had 499/670 historically and 37/72 on everyday. '
              'On the prior panel 109 and split 109 had 32/72. The first coverage DPO and SimPO had 23/72 each and 426/670 historically. '
              'Those models have no score on this new panel.','',
              '## Fresh paired comparisons','']
    for a,b in COMPARISONS:
        p = suites['fresh']['comparisons'][b+'_vs_'+a]
        stats = p['statistics']
        lo,hi = stats['bootstrap_95_pp']
        lines += [f"**{NAMES[b]} versus {NAMES[a]}** gained {len(p['gains'])} and lost {len(p['losses'])} "
                  f"for a net {p['net']:+d} conversations ({stats['gain_pp']:+.1f} percentage points). "
                  f"The 95% family bootstrap interval was {lo:+.1f} to {hi:+.1f} points. "
                  f"The two-sided family sign-flip p-value was {stats['sign_flip_p']:.4f}. "
                  f"{p['winning_families']} families improved and {p['losing_families']} declined. "
                  f"The smallest net gain after leaving out any one family was {p['worst_leave_one_out_net']:+d}. "
                  f"{len(p['changes'])} conversations had a different proposal or grade.",'']
    lines += ['The bootstrap used 20,000 whole-family draws. These intervals measure sensitivity to the authored '
              'family mix. They exclude training uncertainty and multiple-comparison adjustment. '
              'Similar labels and vocabulary recur across splits. Family separation does not establish generalization to live users.','',
              '## Where changes reached the user','',
              '| Model | Openings | Follow-ups | Numeric | Missing | Unsupported | Live output median ms | Replayed calls |',
              '|---|---:|---:|---:|---:|---:|---:|---:|']
    for m,r in suites['fresh']['runs'].items():
        cells = [f"{r['turns'][k].get('passed',0)}/{sum(r['turns'][k].values())}" for k in
                 ('opening','continuation','numeric','clarification','unsupported')]
        lines.append(f"| {NAMES[m]} | "+' | '.join(cells)+f" | {r['receipt']['output_median_ms']:.1f} | "
                     f"{r['receipt']['sources'].get('recorded',0)} |")
    lines += ['', 'All output calls ran live. Only the control ran the entire fresh workload live. '
              'End-to-end times for replay-assisted runs are not comparable. Unsupported passes credit non-execution. '
              'See [transcripts](conversations.md), [changed grades](changes.md) and [learning curves](learning.md).','',
              '## Browser and decision checks','']
    for m in MODES:
        r = browser[m]
        lines.append(f"- {NAMES[m]} passed {r['passed']}/{r['checked']} live browser checks. "
                     f"Total live inference took {r['receipt']['live_model_seconds']:.1f} seconds.")
    lines.append('')
    for key,value in verdict['gates'].items():
        lines.append(f"- {key.replace('_',' ')} — {'met' if value else 'missed'}")
    for arm,issues in verdict['issues'].items():
        lines += ['', f"**{NAMES[arm]}** "+('had regression flags on '+', '.join(issues)+'.' if issues else
                                          'had no paired regression flags.')]
    lines += ['', 'The research test requires three net gains and improvement in two families against each comparator, '
              'plus development improvement for two seeds. New incorrect calculations and control losses are flagged '
              'conservatively for critical review. The separate roadmap promotion veto also covers any previously correct '
              'answer lost, new browser failure, missing verification or access violation. '
              'The scoring audit checks submitted plans and approvals. All flags are in [the decision record](results.json).','',
              'This study tests the use of rejected answers at one existing choice in a frozen system. '
              'It does not retrain proposal, verification, editing or save recovery. It cannot resolve the value of every form of preference learning.','']
    return '\n'.join(lines)


def score(lock):
    suites = {name:score_suite(name,lock) for name in SUITES}
    browser = {}
    for m in MODES:
        receipt,row = verified('browser',m,lock)
        browser[m] = dict(row,receipt=receipt)
    fit = learning()
    verdict = decision(suites,browser,fit)
    save_text(REPORT/'conversations.md',transcripts(suites['fresh']))
    save_text(REPORT/'results.md',narrative(suites,browser,verdict))
    reports = [f'{s}.json' for s in SUITES]+['results.md','conversations.md','changes.md','learning.md','learning.json']
    seal(REPORT/'results.json',dict(lock=lab.sha(REPORT/'evaluation-lock.json'),browser=browser,
         verdict=verdict,reports={k:lab.sha(REPORT/k) for k in reports}))
    print('Decision',verdict['gates'],flush=True)


if __name__=='__main__':
    score(check())
