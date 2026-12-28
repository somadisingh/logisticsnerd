"""Capture and recheck Phase 6.1 evidence offline without loading model weights."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import random
import re

import ministral_phase61_audit as research

import check_ministral_phase6 as pilot
import check_ministral_phase6_large as large
import ministral_phase61 as run

read, sha = pilot.read, pilot.sha
ROOT = run.ROOT
RESULT = ROOT / 'results.json'
REVIEW = ROOT / 'review.json'
NAMES = ('stock', 'original', '24', '48')


def capture(folder):
    folder = folder.resolve()
    if not folder.is_relative_to(run.lab.CACHE.resolve()):
        raise ValueError('Use local cache only')
    data = dict(run=read(folder / 'run.json'), parity=read(folder / 'parity.json'), models={})
    for name in NAMES:
        entry = dict(legacy=read(folder / f'{name}-legacy.json'))
        if name != '24':
            entry['development'] = [r for mode in run.MODES for r in read(folder / f'{name}-{mode}.json')]
        if name in ('24', '48'):
            path = folder / name / 'pass-1'
            entry['trace'] = read(path / 'trace.json')
            entry['screen'] = read(path / 'validation.json')
            if (sha(path / 'adapters.safetensors') != entry['trace']['adapter'] or
                    sha(path / 'adapter_config.json') != entry['trace']['config']):
                raise ValueError('Adapter changed')
        data['models'][name] = entry
    return data


def verify(data):
    train, dev, valid = run.audit()
    if data['run'] != dict(files=run.fingerprints(), settings=run.study.BASE,
                           model=run.ev.lines(run.ev.STOCK)[0]):
        raise ValueError('Changed inputs')
    parity = data['parity']
    if len(parity) != 2 or any(not 0 <= v['8'] <= .001 for v in parity.values()):
        raise ValueError('Loss parity failed')
    order = [(k, 1) for k, _ in random.Random(41).sample(train, 48)]
    old = read(run.OLD)['sweep/reference']
    large.check_run(old['run'], '2', run.study.BASE | {'epochs': 3}, 48, True)
    models = data['models']
    stock = read(run.sft.ROOT / 'screen.json')['stock']
    if models['stock']['legacy'] != stock or set(models) != set(NAMES):
        raise ValueError('Incorrect stock replay or model list')
    if models['24']['trace']['steps'] != models['48']['trace']['steps'][:24]:
        raise ValueError('Midpoint mismatch')
    for name, entry in models.items():
        rows = entry['legacy']
        pilot.verify_rows(rows, valid)
        if name in ('24', '48'):
            large.check_trace(entry['trace'], order[:int(name)], run.study.configuration(run.study.BASE))
            if entry['trace']['settings'] != run.study.BASE:
                raise ValueError('Changed training recipe')
        if name != 'stock':
            expected = old['48']['rows'] if name == 'original' else entry['screen']
            if [r for r in rows if r['arm'] == '2' or r['id'] == 'claim.1'] != expected:
                raise ValueError('Checkpoint mismatch')
        if name != '24':
            for row, (key, (mode, q, answer)) in zip(entry['development'], run.ev.criteria(dev).items(), strict=True):
                if ((row['id'], row['arm'], row['question']) != (key, mode, q) or
                        not row['tokens'] > 0 or not math.isfinite(row['loss']) or row['loss'] < 0 or
                        'ok' in row or not row['answer'].strip()):
                    raise ValueError('Invalid development row ' + key)
    for split in ('legacy', 'development'):
        for name in NAMES:
            if split in models[name]:
                if [r['tokens'] for r in models[name][split]] != [r['tokens'] for r in models['stock'][split]]:
                    raise ValueError('Reference token counts differ')


def tag(row):
    # Stable pseudonyms prevent a model's position from being repeated across questions.
    blob = json.dumps([row[k] for k in ('id', 'stop', 'answer')], ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()[:8]


def cards(models, split):
    groups = defaultdict(dict)
    for model in models.values():
        for row in model.get(split, []):
            key = tag(row)
            card = (row['answer'], row['stop'])
            if groups[row['id']].setdefault(key, card) != card:
                raise ValueError('Answer identifier collision')
    return groups


def show(models, split, first, last):
    groups = cards(models, split)
    for i, (case, answers) in enumerate(groups.items(), 1):
        if first <= i <= last:
            print(i, case)
            for key, (answer, stop) in sorted(answers.items()):
                print(key, answer.replace('\n', ' '), '' if stop == 'stop' else '[TRUNCATED]')


def training_profile(data):
    """Describe both 48-conversation sets using the same masking rule as the research."""
    old = read(run.OLD)['sweep/reference']['48']['trace']['steps']
    fresh = data['models']['48']['trace']['steps']
    _, pool = research.corpus()
    vocabulary = read(run.sft.pool.ROOT / 'vocabulary.json')
    names = re.compile(r'\b(?:' + '|'.join(map(re.escape, sorted(vocabulary, key=len, reverse=True))) + r')\b')
    new = {r['id']: r['turns'] for r in run.ev.lines(ROOT / 'train.jsonl')}
    profiles = {}
    for name, steps in [('original', old), ('48', fresh)]:
        examples = [pool[r['id']][1] if name == 'original' else new[r['id']] for r in steps]
        profile = research.profile([('clarification', turns) for turns in examples], names)
        profile.update(first_reply_questions=sum(t[0][1].endswith('?') for t in examples),
                       supervised_tokens=sum(r['tokens'] for r in steps),
                       mean_step_loss=sum(r['loss'] for r in steps)/len(steps))
        profiles[name] = profile
    return profiles


def compare(data, review):
    if review['sha256'] != sha(RESULT):
        raise ValueError('Review belongs to another result')
    models = data['models']
    groups = {**cards(models, 'legacy'), **cards(models, 'development')}
    expected = {key for g in groups.values() for key in g}
    if (set(review['decisions']) != expected or sum(map(len, groups.values())) != len(expected)
            or not all(s.strip() for s in review['decisions'].values())):
        raise ValueError('Incomplete or invalid answer review')
    hits = {}
    stats = {}
    for name, entry in models.items():
        stats[name], hits[name] = {}, {}
        for split in ('legacy', 'development'):
            if split not in entry:
                continue
            rows = entry[split]
            correct = {r['id'] for r in rows if review['decisions'][tag(r)] == 'pass'}
            if any(r['stop'] != 'stop' and r['id'] in correct for r in rows):
                raise ValueError('Passed a truncated response')
            hits[name][split] = correct
            section = {}
            for group in ['total', *dict.fromkeys(r['arm'] for r in rows)]:
                subset = [r for r in rows if group == 'total' or r['arm'] == group]
                section[group] = dict(correct=sum(r['id'] in correct for r in subset),
                                      count=len(subset), loss=round(pilot.loss(subset), 5))
            stats[name][split] = section
    for split in ('legacy', 'development'):
        for base in ('stock', 'original'):
            for name in ('24', '48'):
                if split in hits[name]:
                    before, after = hits[base][split], hits[name][split]
                    stats[name][split]['vs_'+base] = dict(gained=sorted(after-before), lost=sorted(before-after))
    original = read(run.sft.ROOT / 'review.json')
    prev = {r['id'] for r in models['stock']['legacy'] if r['ok']} ^ set(original['flips']['stock'])
    if prev != hits['stock']['legacy']:
        raise ValueError('Legacy review disagrees with the prior baseline')
    for baseline in ('stock', 'original'):
        before = hits[baseline]['development']
        after = hits['48']['development']
        by_task = {}
        for task in run.MODES:
            keys = {r['id'] for r in models['48']['development'] if r['arm'] == task}
            by_task[task] = dict(gained=len((after-before) & keys), lost=len((before-after) & keys))
        stats['48']['development']['vs_'+baseline]['by_task'] = by_task
    also = review['exploratory']['also_credit']
    eligible = {tag(row) for entry in models.values() for row in entry.get('development', [])
                if row['arm'] == 'ask' and row['stop'] == 'stop' and review['decisions'][tag(row)] != 'pass'}
    if not set(also) <= eligible or not all(also.values()):
        raise ValueError('Unexpected sensitivity decision')
    stats['sensitivity'] = {}
    for name in ('stock', 'original', '48'):
        answers = models[name]['development']
        extra = sum(tag(r) in also for r in answers)
        stats['sensitivity'][name] = dict(
            ask_with_check_instructions=stats[name]['development']['ask']['correct'] + extra,
            ask_question_marks=sum('?' in r['answer'] for r in answers if r['arm'] == 'ask'),
            other_question_marks=sum('?' in r['answer'] for r in answers if r['arm'] != 'ask'))
    stats['training'] = training_profile(data)
    return stats


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture', type=Path)
    p.add_argument('--show', choices=['legacy', 'development'])
    p.add_argument('--first', type=int, default=1)
    p.add_argument('--last', type=int, default=60)
    args = p.parse_args()
    data = capture(args.capture) if args.capture else read(RESULT)
    verify(data)
    if args.capture:
        run.sft.dump(RESULT, data)
    elif args.show:
        show(data['models'], args.show, args.first, args.last)
    else:
        print(json.dumps(compare(data, read(REVIEW)), indent=2))


if __name__ == '__main__':
    main()
