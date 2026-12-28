"""One sealed everyday evaluation. No training or application changes."""
from collections import Counter
from pathlib import Path
import subprocess
import sys

import parcel5_split_eval as previous
from parcel5_daily_model import FOLDER, selector
from parcel5_context_data import additions, history, overlap
from parcel5_split_train import HERE, PREV_WORK, WORK, checkpoint, digest, ev, lab, save, trial
from parcel_sft import TAG

REPORT = previous.REPORT.parent / FOLDER.parent.name
DRIVER = 'scripts/parcel5_daily_model.py'
MODES = selector.MODES
AREAS = ('ops', 'cost', 'service')


def models():
    previous.check()
    weights = selector.confirm()
    commit = subprocess.check_output(['git', 'rev-parse', TAG + '^{commit}'], cwd=lab.ROOT, text=True)
    return dict(tag=TAG, commit=commit.strip(), manifest=trial.verify(),
                coverage=weights['coverage'], reference=weights['relation'])


def panel():
    from parcel5_daily_ops import cases as ops
    from parcel5_daily_cost import cases as cost
    from parcel5_daily_service import cases as service

    cases = ops() + cost() + service()
    for area in AREAS:
        part = [c for c in cases if c['family'].startswith(area + '-')]
        families = Counter(c['family'] for c in part)
        if (Counter(len(c['turns']) for c in part) != {1: 8, 2: 14, 3: 2}
                or len(families) != 6 or set(families.values()) != {4}
                or sum(s['expected'] is None and not s.get('missing')
                       for c in part for s in c['checks']) != 1):
            raise ValueError('Unexpected case mix for ' + area)
    if len(cases) != 72 or len({c['id'] for c in cases}) != len(cases):
        raise ValueError('Duplicate or missing cases')
    turns = {}
    for c in cases:
        for i, (q, step) in enumerate(zip(c['turns'], c['checks'], strict=True), 1):
            if step['expected'] is None and not step.get('parcel_response'):
                raise ValueError('Missing parcel response check')
            turns[f"{c['id']}/{i}"] = q
    prior = history() + list(additions().values())
    for work in (PREV_WORK, WORK):
        prior.extend(q for c in ev.read(work / 'evaluation/fresh.json') for q in c['turns'])
    prior.extend(row[k] for row in ev.read(previous.REPORT / 'contrast.json')
                 for k in ('previousRequest', 'question'))
    within = max(overlap({k: q}, list(turns.values())[:i]) for i, (k, q) in enumerate(turns.items()))
    return cases, dict(prior=len(prior), distinct_prior=len(set(prior)),
                       max_prior=overlap(turns, prior), max_within=within)


def freeze():
    from parcel5_daily_keys import verify_keys

    model = models()
    cases, similarity = panel()
    keys = verify_keys(cases, trial.BENCH)
    prompts = trial.BENCH['questions'](cases)
    if any(set(p) != {'id', 'turns'} for p in prompts):
        raise ValueError('Labels in application prompts')
    FOLDER.mkdir(parents=True, exist_ok=True)
    save(FOLDER / 'fresh.json', prompts)
    save(FOLDER / 'unseen-keys.json', cases)
    save(REPORT / 'postgres.json', keys)
    files = [REPORT / 'protocol.md', REPORT / 'postgres.json', FOLDER / 'fresh.json',
             FOLDER / 'unseen-keys.json', previous.REPORT / 'evaluation-lock.json',
             previous.REPORT / 'checkpoint.json', previous.PRIOR / 'training.json']
    files += [HERE / name for name in (
        'parcel5_daily_eval.py', 'parcel5_daily_model.py', 'parcel5_daily_keys.py',
        'parcel5_daily_ops.py', 'parcel5_daily_cost.py', 'parcel5_daily_service.py',
        'parcel5_context_conversations.py', 'parcel-sft16-cases.py', 'parcel5_context_data.py',
        'parcel5_split_eval.py', 'parcel5_split_model.py', 'parcel5_split_train.py',
        'parcel5_context_score.py', 'parcel5_context_model.py', 'parcel_sft_eval.py',
        'parcel_sft_score.py', 'parcel16_batch_score.py', 'parcel16_stats.py', 'parcel16_model.py',
        'check-parcel-phase31-keys.py', 'benchmark-parcel-phase33.py', 'evaluate-semantics.mjs',
        'check-semantics.py', 'parcel-sft.sh')]
    plan = dict(models=model, modes=list(MODES), overlap=similarity, cases=len(cases),
                turns=sum(len(c['turns']) for c in cases), numeric=keys['checked'],
                families=Counter(c['family'] for c in cases), key_digest=digest(cases),
                sources={str(p.relative_to(lab.ROOT)): lab.sha(p) for p in files})
    save(REPORT / 'evaluation-lock.json', plan)
    check()
    print('Sealed', plan['cases'], 'cases,', plan['turns'], 'turns,', keys['checked'],
          'PostgreSQL checks.', similarity, flush=True)


def check():
    lock = ev.read(REPORT / 'evaluation-lock.json')
    if lock['models'] != models() or lock['modes'] != list(MODES):
        raise ValueError('Models changed')
    for name, expected in lock['sources'].items():
        if lab.sha(lab.ROOT / name) != expected:
            raise ValueError('Evaluation input changed: ' + name)
    return lock


def audit(mode):
    folder = FOLDER / ('fresh-' + mode)
    data = trial.BENCH['CHECK']['load'](folder / 'run.log')
    if set(data) != {('phase33', 1)}:
        raise ValueError('Missing application run')
    rows = data['phase33', 1]
    prompts = ev.read(FOLDER / 'fresh.json')
    if list(rows) != [q['id'] for q in prompts]:
        raise ValueError('Incomplete scenario list')
    for q in prompts:
        replies = rows[q['id']]
        if (len(replies) != len(q['turns']) or any(r['status'] != 200 or not r['answer']
                or 'could not verify this request' in r['answer'] for r in replies)):
            raise ValueError('Incomplete inference ' + q['id'])
    previous.audit_calls(folder, rows)
    tasks = {selector.stage(r['schema']): (r['prompt'], r['schema'])
             for r in ev.read(previous.PRIOR / 'training.json')}
    weights = {k: checkpoint(p) for k, p in selector.paths_for(mode).items()}
    calls = ev.lines(folder / 'calls.jsonl')
    selector.FOLDER = FOLDER
    previous.verify_trace(calls, mode, selector.responses('fresh', mode), weights, tasks)
    receipt = dict(weights=weights, calls=lab.sha(folder / 'calls.jsonl'),
                   log=lab.sha(folder / 'run.log'), sources=Counter(c['source'] for c in calls),
                   stages=Counter(c['stage'] for c in calls))
    return receipt, rows


def score():
    lock = check()
    cases = ev.read(FOLDER / 'unseen-keys.json')
    runs = {}
    for mode in MODES:
        receipt, rows = audit(mode)
        if ev.read(FOLDER / ('fresh-' + mode) / 'verified.json') != receipt:
            raise ValueError('Changed trace')
        if mode == 'stock':
            ref = {c['id']: trial.BENCH['classify'](c, rows[c['id']], []) for c in cases}
        r = previous.summarize(cases, rows, ref)
        r.update(previous.detail(cases, rows))
        r.update(responses=rows, receipt=receipt)
        for label, subset in [('single', 1), ('multi', 2)]:
            r[label] = Counter(r['outcomes'][c['id']] for c in cases if min(2, len(c['turns'])) == subset)
        r['areas'] = {area: Counter(r['outcomes'][c['id']] for c in cases
                                    if c['family'].startswith(area + '-')) for area in AREAS}
        if any((r['outcomes'][k] == 'passed') != all(x == 'passed' for x in steps)
               for k, steps in r['steps'].items()):
            raise ValueError('Inconsistent conversation and turn scores')
        runs[mode] = r
        print(mode, r['current'], 'multi', r['multi'], 'followups', r['turns']['continuation'], flush=True)
    comparisons = {}
    for left, right in (('stock', 'split'), ('stock', 'coverage'), ('coverage', 'split')):
        a, b = runs[left], runs[right]
        pair = previous.compare(a['outcomes'], b['outcomes'], a['responses'], b['responses'])
        pair['statistics'] = previous.family_test(cases, a['outcomes'], b['outcomes'])
        comparisons[right + '_vs_' + left] = pair
    # The existing isolation checker uses the split trace under its module's output root.
    old = previous.FOLDER
    try:
        previous.FOLDER = FOLDER
        isolation = previous.check_isolation('fresh', FOLDER / 'fresh-coverage',
                                             runs['coverage']['responses'], runs['split']['responses'])
    finally:
        previous.FOLDER = old
    save(REPORT / 'results.json', dict(models=lock['models'], cases=cases, runs=runs,
                                       comparisons=comparisons, isolation=isolation))
    print('Verified and scored all three arms.', flush=True)


def run():
    for mode in MODES:
        check()
        folder = FOLDER / ('fresh-' + mode)
        if not folder.exists():
            trial.prior.run_application('fresh', mode, FOLDER, DRIVER)
        receipt, _ = audit(mode)
        save(folder / 'verified.json', receipt)
        print('Verified', mode, receipt['stages'], receipt['sources'], flush=True)
    score()


if __name__ == '__main__':
    {'freeze': freeze, 'check': check, 'run': run, 'score': score}[sys.argv[1]]()
