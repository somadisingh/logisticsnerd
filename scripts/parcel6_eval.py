"""Seal the Phase 6 comparison, run the unchanged application and verify its trace."""
from collections import Counter
import math
from statistics import median
import sys

from parcel5_split_eval import verify_trace
from parcel6_inputs import BENCH, EVERYDAY, PRIOR, archived
from parcel6_model import CONTROL, FOLDER, RUNS, paths_for, selector_mode, stage, stock_cache
from parcel6_train import (ARMS, HERE, REPORT, WORK, baseline, checkpoint, digest, ev,
                           lab, seal, sources, verify)
from parcel_sft_eval import browser_score, run_application
from parcel_sft_score import audit_calls

DRIVER = 'scripts/parcel6_model.py'


def model_hashes():
    control, _ = verify()
    result = ev.read(REPORT/'training.json')
    if (digest(ev.read(WORK/'reference.json')) != result['reference']
            or not result['errors'] or any(not 0 <= x <= 0.01 for x in result['errors'])):
        raise ValueError('Changed frozen reference calculation')
    models = {m: {key: checkpoint(path) for key, path in paths_for(m, control).items()}
              for m in (CONTROL, *ARMS, 'split')}
    split = ev.read(EVERYDAY/'results.json')['models']
    if models['split'] != {key: split[key] for key in ('coverage', 'reference')}:
        raise ValueError('Wrong split 109 comparator')
    reference = paths_for('split', control)['reference']
    if ev.read(reference/'adapter_config.json') != ev.read(control/'adapter_config.json'):
        raise ValueError('Changed split reference configuration')
    lock = ev.read(REPORT/'training-lock.json')
    for arm in ARMS:
        r = result['runs'][arm]
        if (r != ev.read(WORK/arm/'trace.json') or r['method'] != arm
                or r['initial'] != lock['weights'] or r['lock'] != lab.sha(REPORT/'training-lock.json')
                or r['adapter'] != models[arm]['coverage']
                or ev.read(WORK/arm/'adapter_config.json') != ev.read(control/'adapter_config.json')
                or [s['pairs'] for s in r['steps']] != list(map(len, lock['order']))
                or not all(0 < s['update_norm'] < math.inf and math.isfinite(s['loss']) for s in r['steps'])):
            raise ValueError('Incomplete or unpaired training')
    if len({models[m]['coverage'] for m in (CONTROL, *ARMS)}) != len(ARMS)+1:
        raise ValueError('Unchanged candidate')
    return models


def inputs():
    _, ref = baseline.verify()
    history = ev.read(REPORT/'historical-lock.json')
    panel = ev.read(REPORT/'fresh-lock.json')
    if (panel['panel'] != lab.sha(HERE/'parcel6_panel.py')
            or panel['pairs'] != digest(ev.read(REPORT/'pairs.json'))
            or panel['postgres'] != digest(ev.read(REPORT/'postgres.json'))):
        raise ValueError('Changed panel or answer keys')
    for suite, spec in dict(history, fresh=panel).items():
        cases = ev.read(FOLDER/f'{suite}-keys.json')
        if (digest(cases) != spec['keys'] or len(cases) != spec['cases']
                or sum(len(c['turns']) for c in cases) != spec['turns']
                or ev.read(FOLDER/f'{suite}.json') != BENCH['questions'](cases)):
            raise ValueError('Changed prompts or keys')
        if suite in ref:
            from parcel6_inputs import export_stock
            rows, source = archived(suite)
            export_stock(suite, source)
            if list(rows) != [c['id'] for c in cases] or set(rows) != set(ref[suite]):
                raise ValueError('Historical IDs differ')
    return dict(history, fresh=panel)


def freeze():
    suites = inputs()
    weights = model_hashes()
    files = [REPORT/n for n in ('training.json', 'training-lock.json', 'protocol.md',
                                'historical-lock.json', 'fresh-lock.json', 'postgres.json')]
    files += [HERE/n for n in (
        'parcel6_inputs.py', 'parcel6_model.py', 'parcel6_panel.py', 'parcel6_score.py', 'parcel6_eval.py',
        'parcel5_daily_keys.py', 'parcel5_baseline.py', 'parcel5_context_conversations.py',
        'parcel5_split_eval.py', 'parcel5_split_model.py', 'parcel5_context_eval.py',
        'parcel5_context_model.py', 'parcel5_context_score.py', 'parcel_sft_model.py',
        'parcel_sft_eval.py', 'parcel_sft_score.py', 'parcel16_batch_score.py', 'parcel16_stats.py',
        'check-parcel-phase31-keys.py', 'benchmark-parcel-phase33.py', 'evaluate-semantics.mjs',
        'check-semantics.py', 'test-parcel-chat.mjs', 'guide_mlx.py', 'parcel-sft.sh',
        'ministral_phase6.py', 'ministral_eval.py', 'guide_services.py', 'parcel6-run.sh')]
    for path in [WORK/arm for arm in ARMS] + [paths_for('split', None)['reference']]:
        files.extend([path/'adapter_config.json', path/'trace.json'])
    files += [PRIOR/'training.json', PRIOR/'regression.json', EVERYDAY/'results.json',
              BENCH['CONTROL'], lab.ROOT/baseline.MANIFEST]
    files += [FOLDER/f'{suite}{suffix}' for suite in suites for suffix in ('.json', '-keys.json')]
    files += [FOLDER/f'{suite}-stock.jsonl' for suite in ('regression', 'everyday')]
    seal(REPORT/'evaluation-lock.json', dict(tag=baseline.TAG, weights=weights, runs=RUNS,
         sources=sources(files), suites=suites))
    check()
    print('All arms sealed', weights, flush=True)


def check():
    lock = ev.read(REPORT/'evaluation-lock.json')
    if (lock['tag'] != baseline.TAG or digest(lock['runs']) != digest(RUNS)
            or any(lab.sha(lab.ROOT/path) != h for path, h in lock['sources'].items())
            or lock['weights'] != model_hashes()):
        raise ValueError('Changed comparison')
    return lock


def audit(suite, mode, lock):
    folder = FOLDER/f'{suite}-{mode}'
    if suite == 'browser':
        rows = browser_score(folder)
    else:
        data = BENCH['CHECK']['load'](folder/'run.log')
        if set(data) != {('phase33', 1)}:
            raise ValueError('Unexpected trial')
        rows = data['phase33', 1]
        questions = ev.read(FOLDER/f'{suite}.json')
        if list(rows) != [q['id'] for q in questions]:
            raise ValueError('Incomplete or reordered conversations')
        for q in questions:
            replies = rows[q['id']]
            if (len(replies) != len(q['turns']) or any('could not verify this request' in r['answer']
                    or ('control' not in q and (r['status'] != 200 or not r['answer'])) for r in replies)):
                raise ValueError('Incomplete inference for ' + q['id'])
        audit_calls(folder, rows)
    tasks = {stage(r['schema']): (r['prompt'], r['schema']) for r in ev.read(PRIOR/'training.json')}
    calls = ev.lines(folder/'calls.jsonl')
    weights = lock['weights'][mode]
    verify_trace(calls, selector_mode(mode), stock_cache(suite, mode), weights, tasks)
    times = [c['ns']/1e6 for c in calls if c['coverage']]
    if not all(t > 0 for t in times):
        raise ValueError('Expected live coverage inference')
    receipt = dict(weights=weights, calls=lab.sha(folder/'calls.jsonl'), log=lab.sha(folder/'run.log'),
                   sources=Counter(c['source'] for c in calls), stages=Counter(c['stage'] for c in calls),
                   coverage_median_ms=median(times), live_model_seconds=sum(c['ns'] for c in calls)/1e9)
    if suite != 'browser':
        receipt['turn_median_ms'] = median(r['ms'] for replies in rows.values() for r in replies)
    return receipt, rows


def verified(suite, mode, lock):
    receipt, rows = audit(suite, mode, lock)
    if ev.read(FOLDER/f'{suite}-{mode}'/'verified.json') != receipt:
        raise ValueError('Changed run trace')
    return receipt, rows


def run():
    lock = check()
    for suite, mode in RUNS:
        path = FOLDER/f'{suite}-{mode}'
        if not path.exists():
            run_application(suite, mode, FOLDER, DRIVER)
        receipt, _ = audit(suite, mode, check())
        seal(path/'verified.json', receipt)
        print('Verified', suite, mode, receipt['stages'], receipt['sources'], flush=True)
    from parcel6_score import score
    score(lock)


if __name__ == '__main__':
    {'freeze': freeze, 'check': check, 'run': run}[sys.argv[1]]()
