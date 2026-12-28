"""Audit the Phase 5 seed corpus offline. No model or training dependencies."""
from collections import Counter
from fractions import Fraction
import json
from math import ceil
import re

import ministral_eval as evaluation
from ministral_conversation import CASES, sha

ROOT = CASES / 'phase-5'
COUNTS = dict(beginner=24, education=24, clarification=20, memory=24,
              arithmetic=28, recovery=20, unsupported=16, workflow=28, mixed=16)


# Separately specified numerical oracles. Arguments are the quantities in user
# messages, in reading order. Each tuple entry covers one complete reply.
def check_returns(sent, returned, claimed, repeated):
    if returned != repeated or claimed == sent - returned:
        raise ValueError('Expected conflicting retention and return counts')
    return ([returned, sent-returned], [])


def distribute(total, count):
    cents, remainder = divmod(total * 100, count)
    return ([Fraction(cents + (i < remainder), 100) for i in range(int(count))], [total])


ORACLES = {
    'kites': lambda n, a, b: ([n-a], [n-a-b]),
    'buttons': lambda n, size: ([ceil(n/size)], [-n % size]),
    'drums': lambda n, size, used: ([n*size], [n*size-used]),
    'sheets': lambda n, held, wet: ([n-held], [n-held-wet]),
    'bunting': lambda cut, roll: ([roll-cut], [(roll-cut)*100]),
    'postage': lambda cost, n, k: ([cost/n], [cost*k/n]),
    'melon': lambda gross, tare: ([gross-tare], [(gross-tare)*1000]),
    'rates': lambda a, x, b, y: ([min(x/a, y/b), max(x/a, y/b)], [abs(x/a-y/b)]),
    'stack': lambda n, h, base: ([n*h], [n*h+base]),
    'splitload': lambda n, vans, corrected: ([n/vans], [corrected/vans]),
    'returnsqty': check_returns,
    'shrink': lambda n, actual: ([n-actual], [100*(n-actual)/n]),
    'wrap': lambda price, n, fee: ([price*n], [price*n+fee]),
    'pace': lambda rate, n, pause: ([n/rate], [60*n/rate+pause]),
    'unload': lambda n, a, b, corrected: ([n-a-b], [n-corrected-b]),
    'demand': lambda n, free, due: ([n-free-due], [n-free]),
    'cartons': lambda n, size, loose, bad: ([n*size+loose], [n*size+loose-bad]),
    'bulk': lambda kg, g, lost: ([kg*1000//g], list(divmod(kg*1000-lost, g))),
    'commission': lambda cost, pct: ([cost*pct/100], [cost*(100-pct)/100]),
    'area': lambda x, y, n: ([x*y/10000], [n*x*y/10000]),
    'trips': lambda n, cap: ([ceil(n/cap)], [(n-1) % cap+1]),
    'stands': lambda n, price, size: ([], [ceil(n/size), price*ceil(n/size)]),
    'queue': lambda n, closed, new, cancelled: ([n-closed+new], [n-closed+new-cancelled]),
    'freight': lambda cost, mass, part: ([cost/mass], [cost*part/mass]),
    'markup': lambda cost, pct: ([cost*(100+pct)/100], [100*pct/(100+pct)]),
    'over': lambda n, got: ([max(0, n-got), max(0, got-n)], [got]),
    'mixunits': lambda packs, need, size: ([], [packs*size-need]),
    'rounding': distribute,
}


def numbers(text):
    return [Fraction(s) for s in re.findall(r'-?\d+(?:\.\d+)?', text)]


def check_math(key, turns):
    inputs = [n for q, _ in turns for n in numbers(q)]
    outputs = tuple(numbers(a) for _, a in turns)
    if key in ORACLES:
        if outputs != ORACLES[key](*inputs):
            raise ValueError(f'{key}: incorrect numerical reply')
    elif inputs or any(outputs):
        raise ValueError(f'{key}: missing numerical oracle')


def protected():
    yield from evaluation.archived_questions()
    for split in evaluation.SPLITS:
        for groups in evaluation.read(evaluation.ROOT / f'{split}.json').values():
            for turns in groups.values():
                yield from (q for q, *_ in turns)
    for folder in ('inference', 'evaluation-v2', 'routing', 'order-memory'):
        for path in (CASES / folder).glob('*.jsonl'):
            for row in evaluation.lines(path):
                if 'question' in row:
                    yield row['question']


def audit():
    paths = {name: ROOT / f'{name}.jsonl' for name in COUNTS}
    if set(paths.values()) != set(ROOT.glob('*.jsonl')):
        raise ValueError('Unexpected or missing corpus file')
    groups, seen, answers = {}, {}, Counter()
    families = {key for split in evaluation.SPLITS
                for group in evaluation.read(evaluation.ROOT / f'{split}.json').values()
                for key in group}
    for name, path in paths.items():
        rows = evaluation.lines(path)
        if len(rows) != COUNTS[name]:
            raise ValueError(f'{name}: wrong count')
        groups[name] = {}
        for row in rows:
            key, turns = row['id'], row['turns']
            if not re.fullmatch('[a-z]+', key) or key in families:
                raise ValueError(f'Invalid or duplicate family {key}')
            families.add(key)
            if len(turns) < (7 if name == 'mixed' else 2):
                raise ValueError(f'{key}: too short')
            for q, a in turns:
                if not q.strip() or not a.strip() or len(a.split()) > 50:
                    raise ValueError(f'{key}: empty turn or long answer')
                tokens = frozenset(evaluation.words(q))
                if tokens in seen:
                    raise ValueError(f'{key}: duplicate question with {seen[tokens]}')
                seen[tokens] = key
                answers[a] += 1
            if (key in ORACLES) != (name == 'arithmetic'):
                raise ValueError(f'{key}: wrong category')
            check_math(key, turns)
            groups[name][key] = turns
    if len(ORACLES) != COUNTS['arithmetic'] or max(answers.values()) > 1:
        raise ValueError('Unused oracle or repeated answer')
    evaluation.check_splits({'seed': groups}, set(protected()))
    return groups


def hashes():
    return {p.name: sha(p) for p in sorted(ROOT.glob('*.jsonl'))}


if __name__ == '__main__':
    corpus = audit()
    if hashes() != evaluation.read(ROOT / 'manifest.json'):
        raise ValueError('Corpus changed since review')
    lengths = [len(turns) for group in corpus.values() for turns in group.values()]
    print(f'{len(lengths)} conversations, {sum(lengths)} replies, '
          f'{len(ORACLES)} arithmetic conversations verified')
