"""Score every sealed trajectory and preserve paired gains, regressions and evidence."""
from collections import Counter
from statistics import median

from parcel5_context_score import first_change
from parcel16_batch_score import detail
from parcel16_stats import paired as family_test
from parcel6_eval import check, verified
from parcel6_inputs import BENCH, EVERYDAY, archived
from parcel6_model import CONTROL, FOLDER, RUNS
from parcel6_panel import invariants
from parcel6_train import ARMS, REPORT, baseline, ev, lab, seal
from parcel_sft_score import paired, summarize

LABELS = {CONTROL: 'Previous 109', 'split': 'Split 109', 'dpo': 'DPO', 'simpo': 'SimPO'}


def compare(cases, left, right, fresh):
    a, b = left['outcomes'], right['outcomes']
    pair = paired(a, b)
    pair['changes'] = {}
    for key in a:
        change = first_change(left['responses'][key], right['responses'][key])
        if change['fields'] != ['unchanged proposals'] or a[key] != b[key]:
            pair['changes'][key] = dict(before=a[key], after=b[key], first=change)
    if 'steps' in left:
        pair['lost_turns'] = [[k, i] for k, steps in left['steps'].items()
                              for i, (x, y) in enumerate(zip(steps, right['steps'][k], strict=True), 1)
                              if x == 'passed' and y != x]
        pair['new_wrong_turns'] = [[k, i] for k, steps in left['steps'].items()
                                   for i, (x, y) in enumerate(zip(steps, right['steps'][k], strict=True), 1)
                                   if x != 'incorrect' and y == 'incorrect']
    if fresh:
        pair['statistics'] = family_test(cases, a, b)
    return pair


def report(cases, rows, reference, suite, receipt):
    data = summarize(cases, rows, reference)
    data.update(receipt=receipt, responses=rows)
    data['by_length'] = {str(n): Counter(data['outcomes'][c['id']] for c in cases if len(c['turns']) == n)
                         for n in sorted({len(c['turns']) for c in cases})}
    data['multi'] = Counter(data['outcomes'][c['id']] for c in cases if len(c['turns']) > 1)
    if suite != 'regression':
        data.update(detail(cases, rows))
        if any((data['outcomes'][key] == 'passed') != all(v == 'passed' for v in steps)
               for key, steps in data['steps'].items()):
            raise ValueError('Conversation and turn scores disagree')
    if suite == 'fresh':
        data['invariants'] = invariants(cases, rows, BENCH)
        data['areas'] = {area: Counter(data['outcomes'][c['id']] for c in cases
                                      if c['family'].split('-')[0] == area)
                         for area in sorted({c['family'].split('-')[0] for c in cases})}
        oracle = ev.read(REPORT/'postgres.json')['answers']
        data['nonverbatim_numeric_passes'] = [
            name for key, replies in rows.items() for i, reply in enumerate(replies, 1)
            if (name := f'{key}/{i}') in oracle and data['steps'][key][i-1] == 'passed'
            and reply['answer'] != oracle[name]]
    return data


def score_suite(suite, lock, refs):
    cases = ev.read(FOLDER/f'{suite}-keys.json')
    fresh = suite == 'fresh'
    if fresh:
        receipt, rows = verified(suite, CONTROL, lock)
        ref = {c['id']: BENCH['classify'](c, rows[c['id']], []) for c in cases}
    else:
        rows, folder = archived(suite)
        receipt = ev.read(folder/'verified.json')
        ref = refs[suite]
    runs = {CONTROL: report(cases, rows, ref, suite, receipt)}
    if runs[CONTROL]['outcomes'] != ref:
        raise ValueError('Reference score changed')
    for name, mode in RUNS:
        if name == suite and mode != CONTROL:
            receipt, rows = verified(suite, mode, lock)
            runs[mode] = report(cases, rows, ref, suite, receipt)
    contrasts = [(CONTROL, m) for m in runs if m != CONTROL] + [('simpo', 'dpo')]
    if fresh:
        contrasts.extend(('split', m) for m in ARMS)
    comparisons = {b+'_vs_'+a: compare(cases, runs[a], runs[b], fresh) for a, b in contrasts}
    result = dict(lock=lab.sha(REPORT/'evaluation-lock.json'), cases=cases, runs=runs,
                  comparisons=comparisons)
    seal(REPORT/f'{suite}.json', result)
    print(suite, {m: r['current'] for m, r in runs.items()}, flush=True)
    return result


def transcripts(fresh):
    oracle = ev.read(REPORT/'postgres.json')['answers']
    lines = ['# Phase 6 fresh conversations', '',
             'Each chat starts clean. Identical answers with the same turn grade are grouped.', '']
    runs = fresh['runs']
    for c in fresh['cases']:
        key = c['id']
        lines += [f"## {key} · {c['family']}", '',
                  ' · '.join(f"{LABELS[m]} **{r['outcomes'][key]}**" for m, r in runs.items()), '']
        for i, (question, step) in enumerate(zip(c['turns'], c['checks'], strict=True)):
            lines += [f'**{i+1}.** {question}', '']
            if step['expected'] is None:
                lines += [f"Expected a question about the {step['missing']}." if step.get('missing')
                          else 'Expected no calculation for this unsupported request.', '']
            else:
                lines += ['**PostgreSQL reference**', '', '~~~text', oracle[f'{key}/{i+1}'], '~~~', '']
            grouped = {}
            for m, r in runs.items():
                turn = (r['steps'][key][i], r['responses'][key][i]['answer'])
                grouped.setdefault(turn, []).append(LABELS[m])
            for (outcome, text), models in grouped.items():
                lines += [f"**{', '.join(models)}** · {outcome}", '', '~~~text', text, '~~~', '']
    return '\n'.join(lines)


def summary(suites, browser):
    lines = ['# Phase 6 preference comparison', '',
             'The primary comparison is DPO against frozen previous 109 on whole fresh conversations. '
             'All turns must pass. The [protocol](protocol.md) fixes the scoring and training decisions.', '',
             '| Panel | Model | Passed | Multi-turn passes | Withheld | Incorrect | Gains | Losses | Newly incorrect |',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for name, suite in suites.items():
        for m, r in suite['runs'].items():
            totals, multi = r['current'], r['multi']
            lines.append(f"| {name} | {LABELS[m]} | {totals.get('passed',0)}/{sum(totals.values())} "
                         f"| {multi.get('passed',0)}/{sum(multi.values())} | {totals.get('withheld',0)} "
                         f"| {totals.get('incorrect',0)} | {len(r['gains'])} | {len(r['losses'])} "
                         f"| {len(r['new_incorrect'])} |")
    lines += ['', 'Gains, losses and newly incorrect cases use the corresponding 109 control. '
              'Corrected 3.3 scored 499/670 and 37/72 on the two older panels. '
              'It has no score on this fresh panel.', '', '## Fresh trajectories', '',
              '| Model | Openings | Follow-ups | Numeric | Missing inputs | Unsupported | Median coverage ms | Median turn ms |',
              '|---|---:|---:|---:|---:|---:|---:|---:|']
    fresh = suites['fresh']
    for m, r in fresh['runs'].items():
        cells = [r['turns'][k] for k in ('opening', 'continuation', 'numeric', 'clarification', 'unsupported')]
        counts = ' | '.join(f"{v.get('passed',0)}/{sum(v.values())}" for v in cells)
        receipt = r['receipt']
        lines.append(f"| {LABELS[m]} | {counts} | {receipt['coverage_median_ms']:.1f} "
                     f"| {receipt['turn_median_ms']:.1f} |")
    lines += ['', 'Only the control ran every fresh call live. Coverage always ran live. '
              'Reusing unchanged stock decisions shortens the other wall times. '
              'Unsupported passes credit non-execution. They do not grade the explanation.', '']
    for m in ARMS:
        diff = fresh['comparisons'][m+'_vs_'+CONTROL]
        stats = diff['statistics']
        lo, hi = stats['bootstrap_95_pp']
        lines += [f"**{LABELS[m]}** changed complete conversations by {stats['gain_pp']:+.1f} percentage points "
                  f"against previous 109. The 95% family bootstrap interval was {lo:+.1f} to {hi:+.1f} points. "
                  f"The two-sided family sign-flip p-value was {stats['sign_flip_p']:.4f}. "
                  f"Lost passes were {', '.join(diff['losses']) or 'none'}. "
                  f"New incorrect cases were {', '.join(diff['new_incorrect']) or 'none'}.", '']
    lines += ['## Browser and release checks', '']
    for m, r in browser.items():
        lines += [f"- {LABELS[m]} passed {r['passed']}/{r['checked']} browser checks."]
    for m in ARMS:
        issues = []
        for name, suite in suites.items():
            pair = suite['comparisons'][m+'_vs_'+CONTROL]
            if pair['losses'] or pair['new_incorrect'] or pair.get('lost_turns') or pair.get('new_wrong_turns'):
                issues.append(name)
        if Counter(browser[m]['failed']) - Counter(browser[CONTROL]['failed']):
            issues.append('browser')
        evidence = 'Regressions occurred on ' + ', '.join(issues) + '.' if issues else 'No paired losses were flagged.'
        lines += ['', f"**{LABELS[m]}** {evidence}"]
    lines += ['', 'Keep previous 109 as the default. This is an exploratory, single-seed comparison '
              'on authored conversations, with independent human review outstanding. '
              'The plan and recovery examples were review-only. No production release is authorized.', '',
              'Read the [fresh conversations](conversations.md), [fresh scores and invariants](fresh.json), '
              '[everyday regression](everyday.json), [historical regression and controls](regression.json) '
              'and [browser records](results.json).', '']
    return '\n'.join(lines)


def save_text(path, content):
    if not path.exists():
        with path.open('x') as f:
            f.write(content)
    if path.read_text() != content:
        raise ValueError('Different report on rescore')


def score(lock):
    _, refs = baseline.verify()
    suites = {name: score_suite(name, lock, refs) for name in ('fresh', 'everyday', 'regression')}
    browser = {}
    for name, mode in RUNS:
        if name == 'browser':
            receipt, row = verified(name, mode, lock)
            browser[mode] = dict(row, receipt=receipt)
    save_text(REPORT/'conversations.md', transcripts(suites['fresh']))
    save_text(REPORT/'results.md', summary(suites, browser))
    seal(REPORT/'results.json', dict(lock=lab.sha(REPORT/'evaluation-lock.json'), browser=browser,
         reports={n: lab.sha(REPORT/n) for n in ('fresh.json', 'everyday.json', 'regression.json',
                                                'results.md', 'conversations.md')}))
    print('Verified all paired scores.', flush=True)


if __name__ == '__main__':
    score(check())
