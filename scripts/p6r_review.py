"""Independent offline audit of Phase 6 recovery training and development pairs.

This module is only for the pre-fit review. No test answers, text-derived
intent rules or question identifiers are passed to the inference workflow.
"""
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import unicodedata

from parcel16_data import Access, THROUGH, catalog, offer
from ministral_eval import words

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
REPORT = DOCS / 'parcel-phase6-recovery' / 'review.md'
FIELDS = {'id', 'split', 'family', 'question', 'chosen', 'rejected'}
LIMIT = .80


def digest(obj):
    payload = json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


@lru_cache(maxsize=1)
def archive():
    """Accumulate past question texts. Never load the recovery evaluation panel."""
    from parcel5_context_data import additions, history
    from parcel5_daily_eval import PREV_WORK, WORK, previous, ev, FOLDER
    past = history() + list(additions().values())
    for folder in (PREV_WORK/'evaluation', WORK/'evaluation', FOLDER):
        past.extend(q for c in ev.read(folder/'fresh.json') for q in c['turns'])
    past.extend(row[k] for row in ev.read(previous.REPORT/'contrast.json')
                for k in ('previousRequest', 'question'))
    past.extend(json.loads(r['user'])['question'] if r['task']=='coverage' else r['user']
                for r in ev.read(DOCS/'parcel-phase6/pairs.json'))
    # The original Phase 6 panel became regression data upon inspection.
    old = ROOT/'.local-planning/local-ai/parcel-phase6/evaluation'
    past.extend(q for c in ev.read(old/'fresh.json') for q in c['turns'])
    log = (old/'browser-previous/run.log').read_text()
    browser = re.findall(r'(?:\A|\nModel ms [^\n]*\n)([^\n]+) \n', log)
    if len(browser) != 24:
        raise ValueError('Incomplete historical browser transcript')
    past.extend(browser)
    texts = set(past)
    for partition in ('regression', 'everyday', 'fresh'):
        if any(q not in texts for c in ev.read(old/(partition+'.json')) for q in c['turns']):
            raise ValueError('Missing previously tested question from ' + partition)
    return tuple(past)


def fold(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s.casefold())
                   if not unicodedata.combining(c))


@lru_cache(maxsize=1)
def entities():
    names = {fold(name) for values in catalog().values() for name in values}
    return re.compile(r'\b(?:' + '|'.join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + r')\b')


def template(question):
    # Additional check for the same wording with different locations or values.
    text = entities().sub(' ENTITY ', fold(question))
    return tuple(re.findall(r'[a-z]+|#', re.sub(r'\d+(?:\.\d+)?', '#', text.casefold())))


def similarities(rows):
    """Return maxima and every threshold violation, including within partitions."""
    prior = archive()
    previous = [(q, words(q)) for q in sorted(set(prior))]
    seen = []
    collisions = []
    maxima = Counter()
    templates = {template(q): 'archive/' + q for q, _ in previous}
    for r in rows:
        key, q = r['id'], r['question']
        token = words(q)
        if not token:
            raise ValueError('No words in ' + key)
        shape = template(q)
        if shape in templates:
            collisions.append((key, 'reused template', templates[shape]))
        templates[shape] = key
        for p, compare in previous:
            if min(len(compare), len(token)) < min(LIMIT, maxima['archive']) * max(len(compare), len(token)):
                continue
            shared = len(token & compare)
            value = shared / (len(token) + len(compare) - shared)
            maxima['archive'] = max(maxima['archive'], value)
            if value >= LIMIT:
                collisions.append((key, 'archive', p))
        for other, group, compare in seen:
            shared = len(token & compare)
            value = shared / (len(token) + len(compare) - shared)
            category = r['split'] if group == r['split'] else 'cross_split'
            maxima[category] = max(maxima[category], value)
            if value >= LIMIT:
                collisions.append((key, category, other))
        seen.append((key, r['split'], token))
    return dict(prior=len(prior), distinct_prior=len(previous),
                archive_sha256=digest(sorted(set(prior))), maxima=maxima), collisions


def review(rows):
    if not rows or any(set(r) != FIELDS or any(not isinstance(v, str) or not v or v != v.strip()
                                              for v in r.values()) for r in rows):
        raise ValueError('Missing, empty or extraneous fields')
    if len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Duplicate pair ID')
    labels = Counter()
    rejected = Counter()
    directions = Counter()
    families = defaultdict(set)
    counts = Counter()
    alternatives = defaultdict(Counter)
    indicators = defaultdict(Counter)
    names = catalog()
    blocked = []
    for r in rows:
        q, a, b = r['question'], r['chosen'], r['rejected']
        spec = offer(q, names, Access(), THROUGH)
        outcomes = spec.outcomes()
        options = {'guide', 'unavailable', *outcomes}
        if len(options) != 9 or a not in options or b not in options or a == b:
            raise ValueError('Invalid contrast ' + r['id'])
        if a in outcomes:
            choices = {m for v in spec.variants() for m in v['properties']['measure']['enum']}
            if not choices.intersection(outcomes[a]):
                blocked.append(r['id'])
        families[r['family']].add((r['split'], a))
        counts[r['family']] += 1
        labels[r['split'], a] += 1
        rejected[r['split'], b] += 1
        if r['split'] == 'train':
            directions[a, b] += 1
        alternatives[a][b] += 1
        indicators[a].update(dict(catalog=int(bool(entities().search(fold(q)))),
                                  digits=int(bool(re.search(r'\d', q))),
                                  question_mark=int('?' in q)))
    if any(len(group) != 1 for group in families.values()) or set(counts.values()) != {5}:
        raise ValueError('Cross-split or inconsistent scenario family')
    expected = {(s, a): n for a in options for s, n in [('train', 60), ('dev', 15)]}
    if labels != expected or rejected != expected:
        raise ValueError('Unexpected balance or partition')
    if any(n != directions[b, a] for (a, b), n in directions.items()):
        raise ValueError('Asymmetric train contrasts')
    overlap, duplicates = similarities(rows)
    if duplicates:
        raise ValueError(duplicates)
    return dict(sha256=digest(rows), families=len(families), counts=Counter(r['split'] for r in rows),
                overlap=overlap, contrasts=alternatives, indicators=indicators, no_legal_measure=blocked)


def verify(rows):
    lines = REPORT.read_text().splitlines()
    hashes = [s for s in lines if s.startswith('Reviewed SHA-256')]
    if hashes != ['Reviewed SHA-256 `' + digest(rows) + '`']:
        raise ValueError('Review fingerprint mismatch')
    result = review(rows)
    archives = [s for s in lines if s.startswith('Archive SHA-256')]
    if archives != ['Archive SHA-256 `' + result['overlap']['archive_sha256'] + '`']:
        raise ValueError('Archive fingerprint mismatch')
    return result


if __name__ == '__main__':
    from p6r_data import build
    print(json.dumps(verify(build()), ensure_ascii=False, indent=2))
