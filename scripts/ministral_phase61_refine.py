"""Phase 6.1 matched-budget clarification refinement. Offline MLX only."""
import argparse
from contextlib import redirect_stdout
import gc
from io import StringIO
from pathlib import Path

import ministral_phase61 as first

lab, ev, sft = first.lab, first.ev, first.sft
ROOT = first.ROOT.parent / 'refinement'
PRIOR = first.ROOT / 'results.json'
BASE = lab.CACHE / 'phase61-rebuild-01/48/pass-1'


def audit():
    _, dev, valid = first.audit()
    previous = ev.read(PRIOR)
    if previous['run']['files'] != first.fingerprints():
        raise ValueError('Previous run inputs changed')
    old = ev.lines(first.ROOT / 'train.jsonl')
    new = ev.lines(ROOT / 'train.jsonl')
    seen, train = set(), {}
    for a, b in zip(old, new, strict=True):
        key = a['id']
        if key.endswith('-revise'):
            (q, answer), (revision, final) = b['turns']
            if (b != dict(a, turns=b['turns']) or final != a['turns'][1][1]
                    or not answer.endswith('?') or answer.count('?') != 1
                    or first.numbers(answer) or len(answer.split()) > 25
                    or q == a['turns'][0][0] or not revision.strip()):
                raise ValueError('Unexpected revision ' + key)
        elif b != a:
            raise ValueError('Control case changed ' + key)
        train[key] = b['turns']
        for q, answer in b['turns']:
            if not q.strip() or q.casefold() in seen:
                raise ValueError('Invalid or duplicate training prompt')
            seen.add(q.casefold())
    if len(seen) != 102 or sum(t[0][1].endswith('?') for t in train.values()) != 32:
        raise ValueError('Incorrect turn balance')
    pairs = ev.read(ROOT / 'pairs.json')
    if tuple(pairs) != ('missing', 'supplied') or any(len(cases) != 8 for cases in pairs.values()):
        raise ValueError('Expected eight pairs')
    if list(pairs['supplied']) != [k.replace('-missing', '-supplied') for k in pairs['missing']]:
        raise ValueError('Mismatched pairs')
    prior = list(sft.pool.seed.protected())
    for base in (sft.pool.seed.ROOT, sft.pool.ROOT):
        for path in base.glob('*.jsonl'):
            prior.extend(q for r in ev.lines(path) for q, _ in r['turns'])
    prior.extend(q for cases in valid.values() for t in cases.values() for q, *_ in t)
    ev.check_splits({'train': {'refined': train}, 'development': dev, 'pairs': pairs}, prior)
    # The two versions of each case intentionally overlap within the pairs split.
    ev.check_splits({'pairs': pairs}, [q for r in old for q, _ in r['turns']])
    return list(train.items()), dev, valid, pairs


def manifest():
    paths = [ROOT / name for name in ('train.jsonl', 'pairs.json', 'protocol.md')]
    paths += [PRIOR, first.ROOT / 'review.json', Path(__file__)]
    return dict(files={str(p.relative_to(lab.ROOT)): lab.sha(p) for p in paths},
                settings=first.study.BASE, model=ev.lines(ev.STOCK)[0])


def pair_baseline(folder, name, pairs):
    from mlx_lm.tuner.utils import load_adapters
    model, tokenizer = sft.load(41)
    if name == 'rebuilt':
        trace = ev.read(PRIOR)['models']['48']['trace']
        if (lab.sha(BASE / 'adapters.safetensors') != trace['adapter'] or
                lab.sha(BASE / 'adapter_config.json') != trace['config']):
            raise ValueError('Prior adapter changed')
        model = load_adapters(model, str(BASE))
    checks = {mode: {key: [[q, a, []] for q, a in turns] for key, turns in cases.items()}
              for mode, cases in pairs.items()}
    raw = folder / f'{name}-pairs-raw.json'
    with redirect_stdout(StringIO()):
        sft.measure(model, tokenizer, checks, raw)
    rows = ev.read(raw)
    for r in rows:
        del r['ok']
    sft.dump(folder / f'{name}-pairs.json', rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('actions', nargs='+', choices=('train', '24', '48', 'stock', 'rebuilt'))
    args = parser.parse_args()
    folder = args.directory.resolve()
    if not folder.is_relative_to(lab.CACHE.resolve()):
        parser.error('Use the local research cache')
    train, dev, valid, pairs = audit()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / 'run.json'
    if not path.exists():
        sft.dump(path, manifest())
    if ev.read(path) != manifest():
        raise ValueError('Run changed')
    for name in args.actions:
        print('Starting', name, flush=True)
        if name == 'train':
            first.train(folder, train, valid)
            steps = ev.read(folder / '48/pass-1/trace.json')['steps']
            before = ev.read(PRIOR)['models']['48']['trace']['steps']
            if ([r['id'] for r in steps] != [r['id'] for r in before] or
                    sum(r['tokens'] for r in steps) != sum(r['tokens'] for r in before)):
                raise ValueError('Exposure mismatch')
        elif name in ('24', '48'):
            first.evaluate(folder, name, dev | pairs, valid)
        else:
            pair_baseline(folder, name, pairs)
        print('Finished', name, flush=True)
        gc.collect()
        import mlx.core as mx
        mx.clear_cache()


if __name__ == '__main__':
    main()
