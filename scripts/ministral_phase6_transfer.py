"""Evaluate selected Phase 6 checkpoints outside their training objective."""
import argparse
from pathlib import Path

import ministral_phase6 as sft
import ministral_phase6_sweep as study


def main():
    from mlx_lm.tuner.utils import load_adapters

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('name', choices=[*study.VARIANTS, 'midpoint'])
    parser.add_argument('index', type=int, help='Sweep pass number or midpoint arm')
    args = parser.parse_args()
    if args.name == 'midpoint':
        if str(args.index) not in sft.CATEGORIES:
            parser.error('Unknown scale arm')
        folder = (args.root / 'scale' / str(args.index) / 'step-64').resolve()
        expected = dict(arm=str(args.index), limit=128, rank=8, layers=8,
                        rate=2e-5, dropout=0., epochs=1, seed=41)
    else:
        expected = study.BASE | study.VARIANTS[args.name]
        if not 1 <= args.index <= expected['epochs']:
            parser.error('Unknown pass')
        folder = (args.root / 'sweep' / args.name / f'pass-{args.index}').resolve()
    if not folder.is_relative_to(sft.lab.CACHE.resolve()):
        parser.error('Expected local cache')
    trace = sft.ev.read(folder / 'trace.json')
    run = sft.ev.read(folder.parent / 'run.json')
    if (run['settings'] != expected or run['validation'] != sft.lab.sha(sft.VALID) or
            trace['adapter'] != sft.lab.sha(folder / 'adapters.safetensors') or
            trace['config'] != sft.lab.sha(folder / 'adapter_config.json') or
            trace.get('settings', expected) != expected):
        raise ValueError('Checkpoint changed')
    _, valid = sft.inputs()
    model, tokenizer = sft.load(expected['seed'])
    model = load_adapters(model, str(folder))
    sft.measure(model, tokenizer, valid, folder / 'transfer.json')


if __name__ == '__main__':
    main()
