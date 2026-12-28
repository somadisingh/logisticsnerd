"""Offline experiments for step 5 of the logistics roadmap. Never imported by chat."""
import argparse
from pathlib import Path
import subprocess

import ministral_phase6 as sft

lab, ev = sft.lab, sft.ev
HERE = Path(__file__).resolve()
DATA = lab.ROOT / 'docs/parcel-sft'
CACHE = lab.CACHE / 'parcel-sft'
MANIFEST = lab.ROOT / 'docs/parcel-pre5.sha256'
TAG = 'parcel-phase33-corrected-baseline'


def verify():
    frozen = subprocess.check_output(['git', 'show', TAG + ':docs/parcel-pre5.sha256'], cwd=lab.ROOT)
    if MANIFEST.read_bytes() != frozen:
        raise ValueError('Different corrected application manifest')
    for line in frozen.decode().splitlines():
        digest, file = line.split('  ')
        if lab.sha(lab.ROOT / file) != digest:
            raise ValueError('Changed baseline file ' + file)
    return lab.sha(MANIFEST)


def seed(arms, seed=41):
    baseline = verify()
    batches, valid = sft.inputs()
    for arm in arms:
        dest = CACHE / 'coach' / f'{arm}-{seed}'
        dest.mkdir(parents=True)
        options = argparse.Namespace(arm=arm, seed=seed, rank=8, layers=8, rate=2e-5, dropout=0., epochs=1)
        examples = [] if arm == 'stock' else sft.sample(batches[:1], arm, 0)
        sources = [HERE, Path(sft.__file__), sft.VALID, sft.pool.seed.ROOT / 'manifest.json',
                   sft.pool.ROOT / 'manifest.json']
        sft.dump(dest / 'run.json', dict(baseline=baseline, settings=vars(options),
                 model=ev.lines(ev.STOCK)[0], examples=[key for key, _ in examples],
                 sources={str(p.relative_to(lab.ROOT)): lab.sha(p) for p in sources}))
        model, tokenizer = sft.load(seed)
        if not examples:
            sft.measure(model, tokenizer, valid, dest / 'validation.json')
        else:
            sft.train(model, tokenizer, examples, valid, dest, options)
        del model, tokenizer


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('arms', nargs='+', choices=['stock', *sft.CATEGORIES])
    parser.add_argument('--seed', type=int, default=41)
    args = parser.parse_args()
    seed(args.arms, args.seed)
