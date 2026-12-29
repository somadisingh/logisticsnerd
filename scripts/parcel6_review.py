"""Offline second review of the Phase 6 pairs. No model, test cases or scores."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import unicodedata

DOCS = Path(__file__).resolve().parents[1] / 'docs'
REPORT = DOCS / 'parcel-phase6' / 'pair-review.md'
FIELDS = ('coverage', 'status', 'rank')


def digest(rows):
    # Order matters for serialization of the two completions.
    data = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode()
    return hashlib.sha256(data).hexdigest()


def locked(folder, data='training.json', manifest='training-lock.json'):
    root = DOCS / folder
    rows = json.loads((root / data).read_text())
    lock = json.loads((root / manifest).read_text())
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True).encode()
    if hashlib.sha256(payload).hexdigest() != lock['training']:
        raise ValueError('Phase 5 supervision has changed in ' + folder)
    return rows, lock


def supervision():
    """Rebuild the allowed input set by *message* to catch reused Phase 5 slot IDs."""
    batch, _ = locked('parcel-sft16', 'batch-training.json', 'batch-lock.json')
    dialogue, lock = locked('parcel-sft16-dialogue')
    context, _ = locked('parcel-sft16-context')
    if context[:len(dialogue)] != dialogue:
        raise ValueError('Unmatched dialogue history')
    expected = {}
    for data in (batch, context):
        for old in data:
            if old['split'] != 'train' or 'coverage' not in old['target']:
                continue
            key = old['id']
            if data is context:
                key = lock['mapping'].get(key, key)
            family = re.sub(r'[-/]\d+(-full|-partial)?$', '', key)
            if family in {'followups-reach', 'metrics-distinct-by-group'}:
                continue
            item = (family, old['target'])
            if expected.setdefault(old['user'], item) != item:
                raise ValueError('Conflicting source decisions for ' + key)
    # Independently read the legacy training partition, never the development rows.
    legacy = json.loads((DOCS / 'parcel-sft/inventory.json').read_text())['train']
    for family, members in legacy.items():
        for question, span, coverage, *extra in members:
            status, rank, names = extra + ['all', 'none', {}][len(extra):]
            data = dict(entities=names, same_bound={}, question=question, highlighted=span)
            user = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
            if user in expected:
                raise ValueError('Repeated legacy input')
            expected[user] = (family, dict(coverage=coverage, status=status, rank=rank))
    return expected, batch[0]['prompt'], batch[0]['schema'], {r['user'] for r in dialogue}


def normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.casefold())
                   if not unicodedata.combining(c))


def inventory(rows):
    expected, prompt, schema, trained = supervision()
    by_text = defaultdict(list)
    chosen, rejected, directions = Counter(), Counter(), Counter()
    for row in rows:
        key, user = row['id'], row['user']
        good, bad = row['chosen'], row['rejected']
        if (row['prompt'] != prompt or row['schema'] != schema
                or expected.pop(user, None) != (row['family'], good)):
            raise ValueError('Unmatched training input or gold label ' + key)
        data = json.loads(user)
        question = data['question']
        words = question.split()
        if (data['highlighted'] not in {' '.join(words[i:i+n]) for i in range(len(words))
                                       for n in range(1, 5)}
                or any(normalized(name) not in normalized(question)
                       for name in (*data['entities'], *data['same_bound']))):
            raise ValueError('Ungrounded highlight, name or value ' + key)
        for label, count in ((good, chosen), (bad, rejected)):
            if tuple(label) != FIELDS or any(label[f] not in schema['properties'][f]['enum'] for f in FIELDS):
                raise ValueError('Invalid inventory completion ' + key)
            count.update(label.items())
        field = row['contrast']
        directions[field, good[field], bad[field]] += 1
        if (good['coverage'] != 'available' and bad['coverage'] != 'available'
                or bad['coverage'] == 'unknown name' and not data['entities']):
            raise ValueError('Uninformative contrast ' + key)
        by_text[question].append(row)
    if expected:
        raise ValueError('Omitted reviewed supervision')
    if chosen != rejected or any(n != directions[f, b, a] for (f, a, b), n in directions.items()):
        raise ValueError('Unbalanced preference directions')
    for group in by_text.values():
        if len(group) == 1:
            continue
        full, partial = sorted(group, key=lambda r: r['chosen']['coverage'])
        a, b = (json.loads(r['user']) for r in (full, partial))
        fields, subset = a.pop('entities'), b.pop('entities')
        if (a != b or len(fields) != len(subset) + 1 or not subset.items() < fields.items()
                or full['chosen'] != partial['rejected'] or partial['chosen'] != full['rejected']
                or full['family'] != partial['family']):
            raise ValueError('Inconsistent paired catalogs for ' + full['id'])
    # Equal field marginals can conceal correlations between the three labels.
    left, right = (Counter(tuple(r[side].values()) for r in rows) for side in ('chosen', 'rejected'))
    return dict(inputs=len(rows), questions=len(by_text), families=len({r['family'] for r in rows}),
                joint_total_variation=sum((left - right).values()) / len(rows),
                previously_supervised=sum(r['user'] in trained for r in rows),
                contrasts=Counter(r['contrast'] for r in rows),
                label_margins={f: {k: v for (field, k), v in chosen.items() if field == f} for f in FIELDS})


def review(rows):
    tasks = Counter(r['task'] for r in rows)
    if (set(tasks) != {'coverage', 'plan', 'response'} or not 500 <= len(rows) <= 1000
            or len({r['id'] for r in rows}) != len(rows)
            or len({(r['prompt'], r['user']) for r in rows}) != len(rows)):
        raise ValueError('Invalid preference population')
    for row in rows:
        good, bad = row['chosen'], row['rejected']
        if not all(row[k] for k in ('user', 'prompt', 'family', 'contrast')) or not good or not bad or good == bad:
            raise ValueError('Empty or identical comparison ' + row['id'])
        if row['task'] == 'response':
            if not (isinstance(good, str) and isinstance(bad, str)):
                raise ValueError('Expected text alternatives ' + row['id'])
        elif tuple(good) != tuple(bad) or [k for k in good if good[k] != bad[k]] != [row['contrast']]:
            raise ValueError('Expected exactly one disputed decision ' + row['id'])
    coverage = inventory([r for r in rows if r['task'] == 'coverage'])
    return dict(sha256=digest(rows), tasks=tasks, coverage=coverage)


def verify(rows):
    report = review(rows)
    if REPORT.read_text().splitlines().count('Reviewed SHA-256 `' + report['sha256'] + '`') != 1:
        raise ValueError('Pairs changed since independent review')
    return report


if __name__ == '__main__':
    from parcel6_pairs import build
    print(json.dumps(verify(build()), indent=2))
