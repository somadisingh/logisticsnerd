"""Reconstruct frozen inventory calls for retrospective diagnostics. No inference routing."""
import json
from collections import Counter

from local_ai_qlora import MINISTRAL
from parcel16_data import Access, THROUGH, catalog, offer
from parcel6_eval import check, verified
from parcel6_model import CONTROL, FOLDER
from parcel6_train import ARMS, REPORT, WORK, digest, ev, seal


def request(row, user):
    return dict(model=MINISTRAL, stream=False, think=False, keep_alive='5m', format=row['schema'],
                options=dict(temperature=0, seed=41, num_ctx=8192, num_predict=256),
                messages=[dict(role='system', content=row['prompt']), dict(role='user', content=user)])


def prepare():
    lock = check()
    cases = ev.read(FOLDER/'fresh-keys.json')
    arms = {}
    for m in (CONTROL, *ARMS):
        _, replies = verified('fresh', m, lock)
        calls = iter(c for c in ev.lines(FOLDER/f'fresh-{m}'/'calls.jsonl') if c['coverage'])
        by_turn = {}
        for c in cases:
            for i, turn in enumerate(replies[c['id']], 1):
                for j, p in enumerate(turn['proposals']):
                    if 'coverage' not in p:
                        continue
                    call = next(calls)
                    key = f"{c['id']}/{i}"
                    if call['decision'] != p or key in by_turn:
                        raise ValueError('Unmatched call')
                    by_turn[key] = (call, turn['proposals'][j-1]['inspect'])
        if next(calls, None) is not None:
            raise ValueError('Unused decisions')
        arms[m] = by_turn
    samples = []
    counts = Counter()
    for c in cases:
        for i, (q, step) in enumerate(zip(c['turns'], c['checks'], strict=True), 1):
            key = f"{c['id']}/{i}"
            if any(key not in a for a in arms.values()):
                counts['not reached in all arms'] += 1
                continue
            call, span = arms[CONTROL][key]
            if any(a[key][0]['digest'] != call['digest'] for a in arms.values()):
                counts['different request'] += 1
                continue
            spec = offer(q, catalog(), Access(), THROUGH)
            entities = {k: next(iter(v)) for k, v in spec.bindings.items()
                        if len(v) == 1 and next(iter(v)) in catalog()}
            user = json.dumps(dict(entities=entities, same_bound={}, question=q, highlighted=span),
                              ensure_ascii=False, separators=(',', ':'))
            if digest(request(call, user)) != call['digest']:
                counts['unreconstructed'] += 1
                continue
            expected = 'available' if step['expected'] is not None or step.get('missing') else 'missing data'
            samples.append(dict(id=key, digest=call['digest'], prompt=call['prompt'], user=user,
                                expected=expected, observed={k: v[key][0]['decision']['coverage']
                                                            for k, v in arms.items()}))
            counts[expected] += 1
    print(counts, len(samples), 'matched calls')
    if not samples:
        raise ValueError('No byte-matched calls')
    seal(WORK/'probe-inputs.json', dict(counts=counts, samples=samples))


if __name__ == '__main__':
    prepare()
