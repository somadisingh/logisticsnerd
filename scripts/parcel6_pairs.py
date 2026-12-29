"""Offline Phase 6 pair construction. No model outputs or evaluation inputs are read.

Only coverage() is eligible for the frozen 109 adapter. The additional contrasts
in build() are for independent review of behavior outside this three-field task.
"""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
# Set aside whole training families before constructing negatives.
RESERVED = {'metrics-distinct-by-group', 'followups-reach'}
DEFAULTS = {'status': 'all', 'rank': 'none'}


def digest(rows):
    # Keep field order, including the order of the model's JSON completion.
    return hashlib.sha256(json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def read(name):
    return json.loads((ROOT / name).read_text())


def training_sources():
    """Read only train labels, recovering dialogue IDs before merging overlapping corpora."""
    mapping = read('docs/parcel-sft16-dialogue/training-lock.json')['mapping']
    for directory, filename, lock in (
        ('parcel-sft16', 'batch-training', 'batch-lock'),
        ('parcel-sft16-context', 'training', 'training-lock'),
    ):
        path = f'docs/{directory}/{filename}.json'
        rows = read(path)
        expected = read(f'docs/{directory}/{lock}.json')['training']
        if hashlib.sha256(json.dumps(rows, ensure_ascii=False, sort_keys=True).encode()).hexdigest() != expected:
            raise ValueError('Training source changed: ' + path)
        for row in rows:
            if row['split'] != 'train' or 'coverage' not in row['target']:
                continue
            key = row['id']
            if directory == 'parcel-sft16-context':
                key = mapping.get(key, key)
            yield key, path, row

    path = 'docs/parcel-sft/inventory.json'
    script = 'scripts/parcel-sft-examples.mjs'
    hashes = read('docs/parcel-sft/freeze.json')['sources']
    for name in (path, script):
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != hashes[name]:
            raise ValueError('Training source changed: ' + name)
    for row in json.loads(subprocess.check_output(['node', script], cwd=ROOT)):
        if row['split'] == 'train':
            yield row['id'], path, row


def gold():
    rows = {}
    for key, path, row in training_sources():
        family = re.sub(r'[-/]\d+(?:-full|-partial)?$', '', key)
        if family in RESERVED:
            continue
        item = dict(id=key, task='coverage', family=family, source=path, prompt=row['prompt'],
                    schema=row['schema'], user=row['user'], chosen=row['target'])
        if key in rows:
            if rows[key] != item | {'source': rows[key]['source']}:
                raise ValueError('Inconsistent supervision for ' + key)
            continue
        rows[key] = item
    if len({r['user'] for r in rows.values()}) != len(rows):
        raise ValueError('Repeated coverage input')
    return sorted(rows.values(), key=lambda r: digest(r['id']))


def alternatives(row):
    return [field for field, value in DEFAULTS.items() if row['chosen'][field] != value]


def contrast(row, field, other):
    row['contrast'] = field
    row['rejected'] = row['chosen'] | {field: other}


def swap(a, b, field):
    contrast(a, field, b['chosen'][field])
    contrast(b, field, a['chosen'][field])


def coverage():
    """Counterbalance each one-field error with the reverse preference on another input."""
    rows = gold()
    blocked = [r for r in rows if r['chosen']['coverage'] != 'available']
    available = [r for r in rows if r['chosen']['coverage'] == 'available']
    # Neglecting a required field/name must lead to an erroneous acceptance.
    # Changing a status on a blocked request would often be immaterial.
    for r in blocked:
        contrast(r, 'coverage', 'available')
    # Include every identical question asked with and without the named catalog
    # entry. For the other name errors reject 'unknown' only on a bound name.
    unknown = [r for r in blocked if r['chosen']['coverage'] == 'unknown name']
    questions = {json.loads(r['user'])['question'] for r in unknown}
    named = [r for r in available if json.loads(r['user'])['entities']]
    fields = defaultdict(set)
    for r in available:
        fields[r['family']].update(alternatives(r))
    named.sort(key=lambda r: (json.loads(r['user'])['question'] not in questions,
                              bool(fields[r['family']])))
    if len(named) < len(unknown):
        raise ValueError('Insufficient catalog examples')
    for r in named[:len(unknown)]:
        contrast(r, 'coverage', 'unknown name')

    # Only introduce a rank or status on a plain request if its own family
    # has used that field. Prefer reciprocal requests in the same family.
    remaining = (len(available) - len(blocked)) // 2
    free = [r for r in available if 'rejected' not in r]
    plain = [r for r in free if not alternatives(r) and fields[r['family']]]
    specific = [r for r in free if alternatives(r)]
    for r in sorted(plain, key=lambda r: len(fields[r['family']]))[:remaining]:
        allowed = fields[r['family']]
        options = (s for s in specific if allowed.intersection(alternatives(s)))
        other = min(options, key=lambda s: (len(alternatives(s)), s['family'] != r['family']))
        specific.remove(other)
        field = min(allowed.intersection(alternatives(other)), key=lambda k: digest((r['id'], k)))
        swap(r, other, field)
        remaining -= 1

    # Also contrast two explicit scopes, e.g. late versus on time.
    while remaining:
        a, b, field = next((a, b, key) for a in specific for b in specific
                           for key in alternatives(a) if key in alternatives(b)
                           and a['chosen'][key] != b['chosen'][key])
        swap(a, b, field)
        specific.remove(a)
        specific.remove(b)
        remaining -= 1
    for r in free:
        if 'rejected' not in r:
            contrast(r, 'coverage', 'missing data')

    for field in ('coverage', 'rank', 'status'):
        if Counter(r['chosen'][field] for r in rows) != Counter(r['rejected'][field] for r in rows):
            raise ValueError('Unbalanced ' + field)
    for row in rows:
        schema = row['schema']
        for side in ('chosen', 'rejected'):
            choice = row[side]
            if (list(choice) != schema['required'] or
                    any(v not in schema['properties'][k]['enum'] for k, v in choice.items())):
                raise ValueError('Out of grammar: ' + row['id'])
    return rows


def build():
    from parcel6_pairs_review_only import supplemental
    rows = coverage() + list(supplemental())
    if not 500 <= len(rows) <= 1000 or len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Unexpected preference corpus')
    if len({(r['prompt'], r['user']) for r in rows}) != len(rows):
        raise ValueError('Repeated model input')
    for row in rows:
        if row['task'] == 'response':
            if row['chosen'] == row['rejected']:
                raise ValueError('Identical responses: ' + row['id'])
        elif [k for k in row['chosen'] if row['chosen'][k] != row['rejected'][k]] != [row['contrast']]:
            raise ValueError('Expected one decision contrast: ' + row['id'])
    return rows


if __name__ == '__main__':
    pairs = build()
    print(len(pairs), digest(pairs))
    print(Counter((r['task'], r['contrast']) for r in pairs))
