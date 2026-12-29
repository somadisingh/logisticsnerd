"""Offline preference material. Nothing in this module is imported by the application."""
from collections import Counter

LABELS = {
    'C': 'count', 'F': 'freight charge', 'D': 'late hours and fraction of transit time',
    'R': 'carrier performance', 'M': 'weight', 'V': 'volume', 'T': 'transit duration',
    'G': 'guide', 'U': 'unavailable',
}


def parse(data):
    """One heading per scenario family. Only literal questions enter model payloads."""
    for block in data.strip().split('\n\n'):
        heading, *questions = block.splitlines()
        split, choices, family = heading.split()
        chosen, rejected = choices
        if split not in ('train', 'dev') or chosen == rejected or len(questions) != 5:
            raise ValueError('Invalid preference family ' + heading)
        for i, q in enumerate(questions, 1):
            if not q.strip() or q != q.strip():
                raise ValueError('Missing or untrimmed question ' + heading)
            yield dict(id=f'{family}-{i}', split=split, family=family, question=q,
                       chosen=LABELS[chosen], rejected=LABELS[rejected])


def build():
    from p6r_training_general import DATA as general
    from p6r_training_sizes import DATA as sizes
    from p6r_training_service import DATA as service

    rows = [row for source in (general, sizes, service) for row in parse(source)]
    if len(set(r['id'] for r in rows)) != len(rows) or len({r['question'].casefold() for r in rows}) != len(rows):
        raise ValueError('Repeated ID or utterance')
    for split, n in [('train', 60), ('dev', 15)]:
        section = [r for r in rows if r['split'] == split]
        if any(Counter(r[key] for r in section) != dict.fromkeys(LABELS.values(), n)
               for key in ('chosen', 'rejected')):
            raise ValueError('Unexpected label balance in ' + split)
        if split == 'train':
            directions = Counter((r['chosen'], r['rejected']) for r in section)
            if any(count != directions[b, a] for (a, b), count in directions.items()):
                raise ValueError('Missing reverse comparison')
    return rows


if __name__ == '__main__':
    print(Counter((r['split'], r['chosen']) for r in build()))
