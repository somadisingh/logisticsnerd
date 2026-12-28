"""Phase 6.1 only. Pinned MLX model, 48 cases, one pass and local development checks."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
from collections import Counter
import gc
from pathlib import Path
import random
import re
from time import perf_counter

import ministral_phase6 as sft
import ministral_phase6_sweep as study

lab, ev = sft.lab, sft.ev
ROOT = lab.CASES / 'phase-6-1/experiment'
OLD = sft.ROOT / 'large/results.json'
REFERENCE = lab.CACHE / 'phase6-large/sweep/reference/pass-1'
MODES = ('ask', 'ready', 'revise')
AREAS = {'receiving': 12, 'inventory': 12, 'fulfilment': 9, 'delivery': 9, 'returns': 3, 'freight': 3}


def numbers(s):
    return [int(n.replace(',', '')) for n in re.findall(r'\d+(?:,\d{3})?', s)]


def arithmetic():
    # All digits in replies, in dialogue order, including references. Clock arithmetic in minutes.
    return {
        'net': [[6*9, 60-6*9], [8*12, 100-8*12], [5*18, 18-2, 5*(18-2)]],
        'grades': [[47-3, 3], [84-9-5], [32-4, 4, 32-4]],
        'replace': [[8], [7-2], [2]],
        'release': [[7, 9], [36], [18]],
        'holds': [[15, 60-15, 60-15-4], [75-12-7], [44-6-8, 44-8, 8]],
        'effective': [[], [], [12, 6]],
        'transit': [[], [27-21], []],
        'expiry': [[], [], []],
        'partial': [[], [12, 12-8], [14, 14+6]],
        'origin': [[5], [7, 10-7, 5-(10-7)], [9, 10-4, 8]],
        'carton': [[2, 4*2+1], [3*700+250], [2*450+100, 2*(450+100)]],
        'deadline': [[(16-15)*60+25], [], [60-45, 20]],
        'label': [[], [], []],
        'proof': [[], [], []],
        'refund': [[], [], [9, 4]],
        'dock': [[(11-8)*60+30-120], [(15-13)*60+40-90, 2*(160-90)], [90-60]],
    }


def audit():
    rows = ev.lines(ROOT / 'train.jsonl')
    checks = arithmetic()
    expected = [f'{key}-{mode}' for key in checks for mode in MODES]
    if [r['id'] for r in rows] != expected or Counter(r['area'] for r in rows) != AREAS:
        raise ValueError('Unexpected family, order or area count')
    sources = {f'case{i:02}' for i in range(1, 31)} | set(
        'erp states events lots survey tracking refunds detention'.split())
    train, seen = {}, set()
    for r in rows:
        key, mode = r['id'].split('-')
        turns = r['turns']
        if not r['source'] or set(r['source']) - sources or len(turns) not in (2, 3):
            raise ValueError(r['id'])
        if numbers(' '.join(a for _, a in turns)) != checks[key][MODES.index(mode)]:
            raise ValueError('Incorrect quantities in ' + r['id'])
        if turns[0][1].endswith('?') != (mode == 'ask'):
            raise ValueError('Unexpected opening action ' + r['id'])
        for q, a in turns:
            if not q.strip() or not a.strip() or len(a.split()) > 50 or q.casefold() in seen:
                raise ValueError('Blank, repeated or long exchange in ' + r['id'])
            seen.add(q.casefold())
        train[r['id']] = turns
    if len(seen) != 102:
        raise ValueError('Unequal turn budget')
    dev = ev.read(ROOT / 'development.json')
    if tuple(dev) != MODES or any(len(cases) != 20 for cases in dev.values()):
        raise ValueError('Unexpected development design')
    topics = [{k.rsplit('-', 1)[0] for k in cases} for cases in dev.values()]
    if topics[0] != topics[1] or topics[1] != topics[2] or set(checks) & topics[0]:
        raise ValueError('Development family mismatch')
    if len({q for cases in dev.values() for turns in cases.values() for q, a in turns}) != 60:
        raise ValueError('Incomplete or repeated development questions')
    valid = ev.read(sft.VALID)
    prior = list(sft.pool.seed.protected())
    for base in (sft.pool.seed.ROOT, sft.pool.ROOT):
        for path in base.glob('*.jsonl'):
            prior.extend(q for r in ev.lines(path) for q, a in r['turns'])
    prior.extend(q for cases in valid.values() for turns in cases.values() for q, *_ in turns)
    ev.check_splits({'train': {'rebuild': train}, 'development': dev}, prior)
    return list(train.items()), dev, valid


def fingerprints():
    files = [ROOT / name for name in ('train.jsonl', 'development.json', 'protocol.md')]
    files += [sft.VALID, OLD, sft.ROOT / 'screen.json', sft.ROOT / 'review.json',
              Path(__file__), Path(study.__file__), Path(sft.__file__), Path(lab.__file__)]
    return {str(p.relative_to(lab.ROOT)): lab.sha(p) for p in files}


def train(folder, examples, valid):
    """Use the original reference trainer unchanged. Replay an exactly matched prefix at 24."""
    import mlx.core as mx
    from mlx_lm import load
    model, tokenizer = sft.load(41)
    model.eval()
    encoded = [(key, *lab.encode(tokenizer, sft.SYSTEM, turns)) for key, turns in examples]
    cache = study.features(model, encoded, {8})
    parity = study.parity(model, encoded, cache, {8})
    print('Loss parity', parity, flush=True)
    del model
    order = random.Random(41).sample(examples, 48)
    permutation = random.Random(41).sample(range(24), 24)
    prefix = [order[permutation.index(i)] for i in range(24)]
    for size, subset in [(24, prefix), (48, examples)]:
        path = folder / str(size)
        path.mkdir()
        model, _ = load(str(lab.MODEL), tokenizer_config={'trust_remote_code': False,
                                                          'local_files_only': True})
        study.fit(model, tokenizer, study.BASE, cache, subset, valid, path)
        del model
        gc.collect()
        mx.clear_cache()
    mid = ev.read(folder / '24/pass-1/trace.json')
    full = ev.read(folder / '48/pass-1/trace.json')
    if mid['steps'] != full['steps'][:24]:
        raise ValueError('Midpoint differed from full pass')
    sft.dump(folder / 'parity.json', parity)


def evaluate(folder, name, dev, valid):
    from mlx_lm.tuner.utils import load_adapters
    model, tokenizer = sft.load(41)
    if name != 'stock':
        old = ev.read(OLD)['sweep/reference']['48']
        path = REFERENCE if name == 'original' else folder / name / 'pass-1'
        trace = ev.read(path / 'trace.json')
        if (name == 'original' and trace != old['trace']) or (
                lab.sha(path / 'adapters.safetensors') != trace['adapter'] or
                lab.sha(path / 'adapter_config.json') != trace['config'] or
                ev.read(path / 'adapter_config.json') != study.configuration(study.BASE)):
            raise ValueError('Changed adapter or setup')
        model = load_adapters(model, str(path))
    start = perf_counter()
    output = folder / f'{name}-legacy.json'
    sft.measure(model, tokenizer, valid, output)
    legacy = ev.read(output)
    if name == 'stock':
        if legacy != ev.read(sft.ROOT / 'screen.json')['stock']:
            raise ValueError('Stock replay changed')
    else:
        screen = [r for r in legacy if r['arm'] == '2' or r['id'] == 'claim.1']
        if screen != ev.read(path / 'validation.json'):
            raise ValueError('Saved checkpoint does not reproduce the screen')
    if name != '24':
        # No keyword grades on fresh tasks. The regex field is deliberately unused.
        for mode, cases in dev.items():
            checks = {key: [[q, a, []] for q, a in turns] for key, turns in cases.items()}
            raw = folder / f'{name}-{mode}-raw.json'
            with redirect_stdout(StringIO()):
                sft.measure(model, tokenizer, {mode: checks}, raw)
            rows = ev.read(raw)
            for row in rows:
                del row['ok']
            sft.dump(folder / f'{name}-{mode}.json', rows)
            print(name, mode, len(rows), 'answers pending review', flush=True)
    print(name, 'evaluation seconds', round(perf_counter()-start, 2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('actions', nargs='+', choices=['train', 'stock', 'original', '24', '48'])
    args = parser.parse_args()
    folder = args.directory.resolve()
    if not folder.is_relative_to(lab.CACHE.resolve()):
        parser.error('Use the private research cache')
    examples, dev, valid = audit()
    meta = dict(files=fingerprints(), settings=study.BASE, model=ev.lines(ev.STOCK)[0])
    folder.mkdir(parents=True, exist_ok=True)
    manifest = folder / 'run.json'
    if not manifest.exists():
        sft.dump(manifest, meta)
    if ev.read(manifest) != meta:
        raise ValueError('Run inputs changed')
    for action in args.actions:
        print('Starting', action, flush=True)
        if action == 'train':
            train(folder, examples, valid)
        else:
            evaluate(folder, action, dev, valid)
        gc.collect()
        import mlx.core as mx
        mx.clear_cache()


if __name__ == '__main__':
    main()
