"""Prepare separate labels, blind application files and verified stock-call replay."""
import json
from collections import Counter

from parcel5_daily_keys import verify_keys
from parcel6_model import FOLDER
from parcel6_train import REPORT, baseline, digest, ev, lab, seal
from parcel_dialogue_train import digest as phase5_digest
from parcel_sft_eval import BENCH
from parcel_sft_score import audit_calls, summarize

PRIOR = REPORT.parent / 'parcel-sft16-context'
EVERYDAY = REPORT.parent / 'parcel-sft16-daily'


def archived(suite):
    """Use the matching frozen control's own traces, including its verified stock replay."""
    if suite == 'regression':
        source = lab.CACHE/'parcel-sft16-dialogue/evaluation/regression-both109'
        reference = ev.read(PRIOR/'regression.json')
        receipt = reference['runs']['both109']['run']
    elif suite == 'everyday':
        source = lab.CACHE/'parcel-sft16-daily/evaluation/fresh-coverage'
        reference = ev.read(EVERYDAY/'results.json')
        receipt = reference['runs']['coverage']['receipt']
    else:
        raise ValueError('No archive for this suite')
    for key, file in [('calls', 'calls.jsonl'), ('log', 'run.log')]:
        if lab.sha(source/file) != receipt[key]:
            raise ValueError('Changed 109 trace')
    rows = BENCH['CHECK']['load'](source/'run.log')['phase33', 1]
    audit_calls(source, rows)
    return rows, source


def export_stock(suite, folder):
    # Historical calls did not always record stage/weights. Identity of those
    # calls is established by the tagged baseline receipt before this export.
    stock = {}
    for c in ev.lines(folder/'calls.jsonl'):
        if c['coverage'] or 'decision' not in c or c['source'] not in ('stock', 'recorded'):
            continue
        result = c['decision']
        if c.get('stage', 'stock') != 'stock' or 'coverage' in result:
            continue
        if stock.setdefault(c['digest'], result) != result:
            raise ValueError('Inconsistent historical model decisions')
    dest = FOLDER/f'{suite}-stock.jsonl'
    lines = ''.join(json.dumps(dict(digest=k, decision=v, stage='stock', weights='stock')) + '\n'
                    for k, v in stock.items())
    if not dest.exists():
        with dest.open('x') as f:
            f.write(lines)
    if dest.read_text() != lines:
        raise ValueError('Changed stock replay')


def write_suite(suite, cases):
    prompts = BENCH['questions'](cases)
    allowed = {'id', 'turns', 'control'} if suite == 'regression' else {'id', 'turns'}
    if any(set(p) - allowed for p in prompts) or len({p['id'] for p in prompts}) != len(cases):
        raise ValueError('Unexpected evaluation payload')
    seal(FOLDER/f'{suite}.json', prompts)
    seal(FOLDER/f'{suite}-keys.json', cases)
    return dict(cases=len(cases), turns=sum(len(c['turns']) for c in cases), keys=digest(cases))


def history():
    _, scores = baseline.verify()
    results = {}
    for suite, ref in scores.items():
        rows, folder = archived(suite)
        if suite == 'regression':
            cases = BENCH['baseline']()[0]
            plan = ev.read(PRIOR/'regression.json')['plan']
            if (phase5_digest(cases) != plan['cases']
                    or lab.sha(folder.parent/'regression.json') != plan['prompts']
                    or ev.read(folder.parent/'regression.json') != BENCH['questions'](cases)):
                raise ValueError('Historical reference keys changed')
        else:
            report = ev.read(EVERYDAY/'results.json')
            cases = report['cases']
            if report['runs']['coverage']['responses'] != rows:
                raise ValueError('Everyday control trace mismatch')
        if summarize(cases, rows, ref)['outcomes'] != ref:
            raise ValueError('Failed to reproduce the tagged scores')
        results[suite] = write_suite(suite, cases)
        export_stock(suite, folder)
        print('Verified', suite, len(cases), Counter(ref.values()), flush=True)
    seal(REPORT/'historical-lock.json', results)


def fresh():
    from parcel6_panel import panel

    pairs = ev.read(REPORT/'pairs.json')
    questions = [json.loads(r['user'])['question'] if r['task'] == 'coverage' else r['user'] for r in pairs]
    cases, similarity = panel(questions)
    if {c['family'] for c in cases} & {r['family'] for r in pairs}:
        raise ValueError('Training family in fresh panel')
    verified = verify_keys(cases, BENCH)
    if verified['deliveries'] != 6718 or verified['date'] != '2026-12-19':
        raise ValueError('Unexpected replay')
    info = write_suite('fresh', cases)
    info.update(overlap=similarity, pairs=digest(pairs), families=Counter(c['family'] for c in cases),
                postgres=digest(verified), numeric=verified['checked'],
                panel=lab.sha(lab.ROOT/'scripts/parcel6_panel.py'))
    seal(REPORT/'postgres.json', verified)
    seal(REPORT/'fresh-lock.json', info)
    print('Verified fresh panel', info, flush=True)


if __name__ == '__main__':
    import sys
    {'history': history, 'fresh': fresh}[sys.argv[1]]()
