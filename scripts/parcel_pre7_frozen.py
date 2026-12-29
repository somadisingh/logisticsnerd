"""Live Phase 7 research baseline. No archived inference, grades or training cache."""
import json
from pathlib import Path

from parcel5_baseline import adapter_paths, sha
from p6r_head import project
from pre7_model import identify, digest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / 'models/parcel-pre7'
LOCK = ROOT / 'docs/parcel-pre7/evaluation-lock.json'
LOCK_SHA = '51d87c6ed3159271d645032a522fc53acce8517b16e71efe27c08c2fd0b06533'
HEADS = ('output', 'relation')


def verify_heads(coverage, folder=PACKAGE):
    if sha(LOCK) != LOCK_SHA:
        raise ValueError('Changed Pre7 evaluation lock')
    lock = json.loads(LOCK.read_text())
    if lock['admitted'] != ['relation'] or set(lock['weights']) != {'coverage', *HEADS}:
        raise ValueError('Unexpected Pre7 components')
    files = {task: folder / f'{task}.npz' for task in HEADS}
    for task, path in dict(files, coverage=coverage / 'adapters.safetensors').items():
        if path.is_symlink() or sha(path) != lock['weights'][task]:
            raise ValueError('Changed Pre7 weights for ' + task)
    return lock, files


def route(body, lock):
    schema = body['format']
    prompt = body['messages'][0]['content']
    task = identify(digest(prompt), schema, lock['prompts'])
    if task == 'output' and digest([prompt, schema]) != lock['output_task']:
        raise ValueError('Unexpected output task')
    return task if task in lock['weights'] else 'stock'


def load_heads(original, coverage):
    import numpy as np
    lock, files = verify_heads(coverage)
    heads = {}
    for task, path in files.items():
        with np.load(path, allow_pickle=False) as state:
            heads[task] = project(original, dict(state))
    return lambda body: route(body, lock), heads


if __name__ == '__main__':
    lock, files = verify_heads(adapter_paths()['coverage'])
    print('Verified Pre7 for Phase 7', lock['weights'])
