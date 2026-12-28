"""Frozen supervised research baseline for offline parcel comparisons."""
from collections import Counter
import json
from pathlib import Path
import subprocess

from ministral_conversation import MODEL, ROOT, sha

TAG = 'parcel-phase5-109-baseline'
MANIFEST = Path('docs/parcel-phase5-109.json')


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def _manifest():
    raw = git('show', f'{TAG}:{MANIFEST}')
    if (ROOT / MANIFEST).read_bytes() != raw:
        raise ValueError('Research baseline manifest differs from its tag')
    spec = json.loads(raw)
    return spec


def adapter_paths():
    """Verify the inference inputs without loading test cases or grades."""
    spec = _manifest()
    app = spec['application']
    if (spec['tag'] != TAG or git('rev-parse', TAG + '^').decode().strip() != app['commit']
            or git('rev-parse', app['tag'] + '^{commit}').decode().strip() != app['commit']):
        raise ValueError('Unexpected application ancestry')
    manifest = ROOT / 'docs/parcel-pre5.sha256'
    if sha(manifest) != app['manifest']:
        raise ValueError('Changed application manifest')
    for row in manifest.read_text().splitlines():
        digest, name = row.split('  ', 1)
        if sha(ROOT / name) != digest:
            raise ValueError('Changed application file ' + name)
    for name, digest in (spec['model']['weights'] | spec['model']['tokenizer']).items():
        if sha(MODEL / name) != digest:
            raise ValueError('Changed base model file ' + name)

    path = ROOT / spec['adapter_directory']
    for name, digest in spec['files'].items():
        file = path / name
        if file.is_symlink() or file.stat().st_mode & 0o222 or sha(file) != digest:
            raise ValueError('Unfrozen or changed checkpoint file ' + name)
    if spec['adapter_tasks'] != ['coverage'] or spec['other_tasks'] != 'stock':
        raise ValueError('Unexpected task selection')
    return {'coverage': path}


def verify():
    """Verify the reference outcomes separately, for offline scoring only."""
    paths = adapter_paths()
    spec = _manifest()
    weights = spec['files']['adapters.safetensors']
    scores = {}
    for suite, ref in spec['benchmarks'].items():
        source = ROOT / ref['source']
        if sha(source) != ref['sha256']:
            raise ValueError('Changed evaluation ' + suite)
        run = json.loads(source.read_text())['runs'][ref['run']]
        recorded = run['receipt']['weights'] if 'receipt' in run else {'coverage': run['run']['weights']}
        grades = run['outcomes']
        if (recorded != {'coverage': weights} or len(grades) != ref['cases']
                or Counter(grades.values()) != ref['counts']):
            raise ValueError('Unmatched model or scores in ' + suite)
        scores[suite] = grades
    return paths, scores


if __name__ == '__main__':
    paths, scores = verify()
    print(TAG, 'verified', paths['coverage'])
    for name, grades in scores.items():
        print(name, f"{Counter(grades.values())['passed']}/{len(grades)}")
