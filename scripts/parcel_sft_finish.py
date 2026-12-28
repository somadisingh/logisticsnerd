"""Complete saved seed validations and run the remaining offline diagnostics serially."""
import subprocess
import sys

from parcel_sft import CACHE, ev, lab, sft, verify
from parcel_sft_model import checkpoint


def validate(arm):
    from mlx_lm.tuner.utils import load_adapters
    verify()
    folder = CACHE / 'coach' / (arm + '-41')
    run = ev.read(folder / 'run.json')
    path = folder / ('step-' + str(len(run['examples'])))
    checkpoint(path)
    model, tok = sft.load(41)
    load_adapters(model, str(path))
    sft.measure(model, tok, ev.read(sft.VALID), path / 'validation.json')


def run(*command):
    print('Running', *command, flush=True)
    subprocess.run(['bash', 'scripts/parcel-sft.sh', *command], check=True, cwd=lab.ROOT)


def finish():
    verify()
    for arm in ['stock', *sft.CATEGORIES]:
        path = CACHE / 'coach' / (arm + '-41')
        if not path.exists():
            run('scripts/parcel_sft.py', arm)
            continue
        if arm == 'stock':
            ev.read(path / 'validation.json')
            continue
        steps = len(ev.read(path / 'run.json')['examples'])
        final = path / f'step-{steps}'
        checkpoint(final)
        if not (final / 'validation.json').exists():
            run('scripts/parcel_sft_finish.py', arm)
    for name in ('stock', 'primary'):
        run('scripts/parcel_sft_transfer.py',name)


if __name__ == '__main__':
    if len(sys.argv) == 1:
        finish()
    elif sys.argv[1] in sft.CATEGORIES:
        validate(sys.argv[1])
    else:
        raise SystemExit('Invalid seed objective')
