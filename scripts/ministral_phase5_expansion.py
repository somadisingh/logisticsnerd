"""Offline verification of the complete Phase 5 training pool, including the pinned seed."""
from collections import Counter
import re

import ministral_phase5 as seed
from ministral_eval import lines, read, words

ROOT = seed.ROOT / 'expansion'
TARGETS = dict(beginner=300, education=300, clarification=250, memory=300,
               arithmetic=350, recovery=250, unsupported=200, workflow=350, mixed=200)


def check_numbers(family, turns):
    """Substitute the actual replies into balance equations using exact rational arithmetic."""
    (q, a), (follow, reply) = turns
    inputs = seed.numbers(q)
    extra = seed.numbers(follow)
    first = seed.numbers(a)
    final = seed.numbers(reply)
    if family == 'cases':
        need, price = inputs
        size, = extra
        count, cost = final
        return not first and (count-1)*size < need <= count*size and cost == count*price
    if family == 'transfer':
        src, dst, moved = inputs
        reverse, = extra
        x, z = first
        return (x+moved == src and z-moved == dst and
                final == [src+reverse, dst-reverse])
    y, = final
    if family == 'compare':
        if 'quoted' in q:
            total, n, other, m = inputs
        else:
            n, total, m, other = inputs
        x, z = first
        return not extra and x*n == total and z*m == other and y == 100*abs(z-x)
    if family == 'shares':
        count, stores = inputs
        x, left = first
        return (not extra and 0 < left < stores and x*stores+left == count
                and count+y == (x+1)*stores)
    x, = first
    if family in ('short', 'volume', 'reserve', 'loose'):
        n, m, k = inputs
        if family in ('short', 'reserve'):
            return not extra and x+k == y and m+y == n
        t, = extra
        if family == 'volume':
            return x*1000 == n*m*k and y == x*t
        return x-k == n*m and x-y == t*m
    if family == 'subtotal':
        n, price, m, rate = inputs
        return not extra and y == n*price and x-y == m*rate
    if family == 'reverse':
        end, incoming, sent = inputs
        correction, = extra
        return x+incoming-sent == end == y+incoming-correction
    n, m = inputs
    if family in ('packs', 'trips', 'percent', 'length', 'tare'):
        if extra:
            return False
        if family == 'packs':
            return 0 <= y < m and n+y == x*m
        if family == 'trips':
            return 0 < y <= m and n-y == (x-1)*m
        if family == 'percent':
            return x+y == n and 100*y == n*m
        if family == 'length':
            return 100*x == y and n+y == 100*m
        return x+m == n and y == 1000*x
    t, = extra
    checks = {
        'fulfil': x+m == n and y+t == x,
        'holds': x+m == n == y+t,
        'freight': x*m == n and y*m == n*t,
        'discount': (m-x)*100 == m*n and y-t == x,
        'deposit': x+n == m and y+t == x,
        'litres': x*1000 == n*m and y+t*m == x*1000,
        'area': x*10000 == n*m and y == x*t,
        'pace': x*n == m and y-t == 60*x,
    }
    return checks[family]


def hashes():
    files = [ROOT / 'vocabulary.json', *sorted(ROOT.glob('*.jsonl'))]
    return {p.name: seed.sha(p) for p in files}


def check_context(key, turns, entities):
    known = set()
    for q, a in turns:
        known.update(entities.findall(q))
        # Will is also a fictional name. Exclude the auxiliary in a question.
        reply = re.sub(r'^Will the ', '', a)
        unknown = set(entities.findall(reply)) - known
        if unknown:
            raise ValueError(f'{key}: details missing from user history: {unknown}')


def audit():
    if seed.hashes() != read(seed.ROOT / 'manifest.json'):
        raise ValueError('Seed changed')
    original = seed.audit()
    seen = {frozenset(words(q)) for group in original.values()
            for turns in group.values() for q, _ in turns}
    answers = {a for group in original.values() for turns in group.values() for _, a in turns}
    protected = [words(q) for q in set(seed.protected())]
    vocabulary = read(ROOT / 'vocabulary.json')
    entities = re.compile(r'\b(?:' + '|'.join(map(re.escape, vocabulary)) + r')\b')
    if {p.stem for p in ROOT.glob('*.jsonl')} != set(TARGETS):
        raise ValueError('Unexpected expansion files')
    families = Counter()
    topics = set()
    result = {}
    for cat, target in TARGETS.items():
        group = {}
        for row in lines(ROOT / f'{cat}.jsonl'):
            key, turns = row['id'], row['turns']
            match = re.fullmatch(rf'{cat}-([a-z]+)-([0-9]{{2}})', key)
            if not match or key in group or len(turns) < (7 if cat == 'mixed' else 2):
                raise ValueError(f'Invalid ID or length for {key}')
            family = match[1]
            families[f'{cat}-{family}'] += 1
            if cat == 'mixed':
                tags = row['topics']
                if len(set(tags)) != 3 or tags[0] != 'memory-' + family:
                    raise ValueError(f'{key}: expected memory and two other topics')
                topics.update(tags)
            check_context(key, turns, entities)
            for q, a in turns:
                tokens = frozenset(words(q))
                if not tokens or not a.strip() or len(a.split()) > 50 or re.search(r'[@~\[\]{}]', q+a):
                    raise ValueError(f'{key}: blank, long or unfilled turn')
                if tokens in seen or a in answers:
                    raise ValueError(f'{key}: repeated prompt or reply')
                if any(5*len(tokens & other) >= 4*len(tokens | other) for other in protected):
                    raise ValueError(f'{key}: archived prompt overlap')
                seen.add(tokens)
                answers.add(a)
                if cat != 'arithmetic' and re.search(r'\d', q+a):
                    raise ValueError(f'{key}: missing numerical check')
            if cat == 'arithmetic' and not check_numbers(family, turns):
                raise ValueError(f'{key}: numerical mismatch')
            group[key] = turns
        if len(group) + len(original[cat]) != target:
            raise ValueError(f'{cat}: category target mismatch')
        result[cat] = group
    if topics - families.keys():
        raise ValueError('Unknown topic in mixed conversation')
    if hashes() != read(ROOT / 'manifest.json'):
        raise ValueError('Expansion changed since review')
    return original, result


if __name__ == '__main__':
    batches = audit()
    for name in TARGETS:
        lengths = [len(t) for batch in batches for t in batch[name].values()]
        print(f'{name}: {len(lengths)} conversations, {sum(lengths)} replies')
