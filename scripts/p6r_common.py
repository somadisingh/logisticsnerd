"""Offline output-projection experiment. No dependency on the evaluation panel."""
import json
from pathlib import Path
import subprocess

from parcel6_train import baseline, checkpoint, digest, ev, lab, seal, sft, sources

HERE = Path(__file__).resolve().parent
REPORT = lab.ROOT/'docs/parcel-phase6-recovery'
WORK = lab.CACHE/REPORT.name
FOLDER = WORK/'evaluation'
MODES = ('previous', 'supervised', 'preference')
CANDIDATES = MODES[1:]
SEEDS = (41, 73, 109)
RATES = (.001, .004)
PASSES = (1, 2, 4, 8, 12)
METHODS = ('supervised', 'dpo', 'pair', 'anchored')


def materialize(rows):
    from parcel16_data import Access, THROUGH, catalog, offer
    catalog_rows = catalog()
    questions = [r['question'] for r in rows]
    choices = {tuple(offer(q, catalog_rows, Access(), THROUGH).outcomes()) for q in questions}
    if len(choices) != 1:
        raise ValueError('Mixed training schemas')
    inputs = dict(outcomes=choices.pop(), questions=questions)
    data = json.loads(subprocess.check_output(['node', HERE/'p6r_prompt.mjs'],
                      input=json.dumps(inputs).encode(), cwd=lab.ROOT))
    if any(r[k] not in data['options'] for r in rows for k in ('chosen','rejected')):
        raise ValueError('Unavailable choice')
    return data


def freeze():
    from p6r_data import build
    from p6r_review import verify

    control = baseline.adapter_paths()['coverage']
    rows = build()
    verify(rows)
    messages = materialize(rows)
    seal(REPORT/'pairs.json', rows)
    seal(WORK/'messages.json', messages)
    files = [REPORT/n for n in ('plan.md', 'protocol.md', 'pairs.json', 'review.md')]
    files += [HERE/n for n in ('p6r_common.py', 'p6r_data.py', 'p6r_review.py', 'p6r_prompt.mjs',
                               'p6r_head.py', 'p6r_features.py', 'p6r_fit.py', 'parcel6_train.py',
                               'parcel6_landscape.py', 'parcel-sft.sh', 'guide_mlx.py',
                               'parcel5_baseline.py', 'ministral_conversation.py', 'ministral_eval.py')]
    files += sorted(HERE.glob('p6r_training*.py'))
    seal(REPORT/'training-lock.json', dict(weights=checkpoint(control), tag=baseline.TAG,
         sources=sources(files), messages=digest(messages), rows=digest(rows),
         seeds=SEEDS, methods=METHODS, rates=RATES, epochs=PASSES))
    print('Locked', len(rows), 'examples', digest(rows), flush=True)


def check_sources(lock):
    for name, expected in lock['sources'].items():
        if lab.sha(lab.ROOT/name) != expected:
            raise ValueError('Changed source ' + name)


def checked():
    lock = ev.read(REPORT/'training-lock.json')
    check_sources(lock)
    if (lock['tag'] != baseline.TAG or lock['weights'] != checkpoint(baseline.adapter_paths()['coverage'])):
        raise ValueError('Changed baseline')
    rows = ev.read(REPORT/'pairs.json')
    prompts = ev.read(WORK/'messages.json')
    if digest(rows) != lock['rows'] or digest(prompts) != lock['messages']:
        raise ValueError('Changed training data')
    return rows, prompts


if __name__ == '__main__':
    freeze()
