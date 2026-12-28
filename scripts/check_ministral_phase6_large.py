"""Rebuild the scaled Phase 6 experiment tables from pinned, local evidence."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random

import check_ministral_phase6 as pilot
import ministral_phase6 as sft
import ministral_phase6_sweep as study

ROOT = sft.ROOT / 'large'
read, sha = pilot.read, pilot.sha


def design():
    for arm in sft.CATEGORIES:
        yield f'scale/{arm}', arm, study.BASE, 128, [(64, f'step-64'), (128, 'step-128')]
    for name, delta in study.VARIANTS.items():
        params = study.BASE | delta
        yield 'sweep/'+name, '2', params, study.SIZE, [
            (i*study.SIZE, f'pass-{i}') for i in range(1, params['epochs']+1)]


def check_run(run, arm, params, size, swept):
    settings = params if swept else dict(arm=arm, limit=size, seed=41, rank=8, layers=8,
                                         dropout=0., rate=.00002, epochs=1)
    if (run['settings'] != settings or run['model'] != sft.ev.lines(sft.ev.STOCK)[0]
            or run['seed_manifest'] != sha(sft.pool.seed.ROOT / 'manifest.json')
            or run['expansion_manifest'] != sha(sft.pool.ROOT / 'manifest.json')
            or run['validation'] != sha(sft.VALID)
            or run['script'] != sha(Path(study.__file__ if swept else sft.__file__))):
        raise ValueError('Run differs from planned settings or pinned inputs')
    if swept:
        if run['pilot'] != sha(Path(sft.__file__)) or len(run['parity']) < 2:
            raise ValueError('Missing parity tests or changed pilot')
        for case in run['parity'].values():
            if not 0 <= case[str(params['depth'])] <= .001:
                raise ValueError('Masked loss parity error')


def order(batches, arm, params, size):
    rng = random.Random(params['seed'])
    sample = sft.sample(batches, arm, size)
    return [(key, epoch+1) for epoch in range(params['epochs'])
            for key, _ in rng.sample(sample, len(sample))]


def check_trace(trace, expected, config):
    steps = trace['steps']
    if [(r['id'], r['epoch']) for r in steps] != expected:
        raise ValueError('Incorrect training sample, ordering or epoch')
    if any(r['tokens'] <= 0 or not math.isfinite(r['loss']) or r['loss'] < 0 for r in steps):
        raise ValueError('Malformed token counts or losses')
    # Q and O are 4096 x 4096, V is 1024 x 4096, MLP down is 4096 x 14336.
    lora = config['lora_parameters']
    width = 2*8192 + 5120 + (18432 if 'mlp.down_proj' in lora['keys'] else 0)
    if trace['parameters'] != width*lora['rank']*config['num_layers']:
        raise ValueError('Incorrect parameter count')
    if trace['config'] != hashlib.sha256(
            (json.dumps(config, indent=2)+'\n').encode()).hexdigest():
        raise ValueError('Adapter configuration mismatch')


def capture(folder):
    data = {}
    if not folder.resolve().is_relative_to(sft.lab.CACHE.resolve()):
        raise ValueError('Expected the local Phase 6 cache')
    for name, arm, params, size, checkpoints in design():
        trial = folder / name
        entry = dict(run=read(trial / 'run.json'))
        for n, suffix in checkpoints:
            checkpoint = trial / suffix
            trace = read(checkpoint / 'trace.json')
            if (trace['adapter'] != sha(checkpoint / 'adapters.safetensors') or
                    trace['config'] != sha(checkpoint / 'adapter_config.json')):
                raise ValueError(f'Checkpoint changed: {checkpoint}')
            entry[str(n)] = dict(trace=trace, rows=read(checkpoint/'validation.json'),
                                 config=read(checkpoint/'adapter_config.json'))
        data[name] = entry
    data['transfer'] = read(folder / 'sweep/reference/pass-3/transfer.json')
    data['memory_transfer'] = read(folder / 'scale/3/step-64/transfer.json')
    replay = folder / 'replay/1/step-64'
    if replay.exists():
        prior = folder / 'scale/1/step-64'
        for name in ['adapters.safetensors', 'adapter_config.json', 'validation.json']:
            if sha(prior / name) != sha(replay / name):
                raise ValueError(f'Replayed checkpoint differs: {name}')
        if (read(prior / 'trace.json')['steps'] != read(replay / 'trace.json')['steps'] or
                read(prior.parent / 'run.json') != read(replay.parent / 'run.json')):
            raise ValueError('Replayed run settings or training losses differ')
        data['replay'] = dict(adapter=sha(replay/'adapters.safetensors'),
                              validation=sha(replay/'validation.json'), matched_steps=64)
    return data


def validate(data, batches, valid):
    if 'replay' in data:
        saved = data['scale/1']['64']
        digest = hashlib.sha256((json.dumps(saved['rows'], ensure_ascii=False, indent=2)+'\n').encode())
        if data['replay'] != dict(adapter=saved['trace']['adapter'], validation=digest.hexdigest(),
                                 matched_steps=len(saved['trace']['steps'])):
            raise ValueError('Replay mismatch')
    pilot.verify_rows(data['memory_transfer'], valid)
    if [r for r in data['memory_transfer'] if r['arm'] == '3'] != data['scale/3']['64']['rows']:
        raise ValueError('Reloaded memory checkpoint differs from the original evaluation')
    pilot.verify_rows(data['transfer'], valid)
    replay = [r for r in data['transfer'] if r['arm'] == '2' or r['id'] == 'claim.1']
    if replay != data['sweep/reference']['144']['rows']:
        raise ValueError('Reloaded validation differs from the in-memory screen')
    for name, arm, params, size, checkpoints in design():
        entry = data[name]
        swept = name.startswith('sweep/')
        check_run(entry['run'], arm, params, size, swept)
        expected = order(batches, arm, params, size)
        earlier = []
        for n, _ in checkpoints:
            item = entry[str(n)]
            trace = item['trace']
            if item['config'] != study.configuration(params):
                raise ValueError('Wrong adapter configuration')
            if swept and trace['settings'] != params:
                raise ValueError('Wrong sweep settings')
            check_trace(trace, expected[:n], item['config'])
            if trace['steps'][:len(earlier)] != earlier:
                raise ValueError('Training trace is discontinuous')
            earlier = trace['steps']
            subset = study.screen(valid) if swept else (valid if n == size else {arm: valid[arm]})
            pilot.verify_rows(item['rows'], subset)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path)
    args = parser.parse_args()
    batches, valid = sft.inputs()
    file = ROOT / 'results.json'
    if args.capture:
        data = capture(args.capture)
        validate(data, batches, valid)
        sft.dump(file, data)
        return
    data = read(file)
    validate(data, batches, valid)
    review = read(ROOT / 'review.json')
    stock = read(sft.ROOT/'screen.json')['stock']
    if review['sha256'] != sha(file) or review['baseline'] != sha(sft.ROOT/'screen.json'):
        raise ValueError('Review does not match transcripts')
    if review['baseline_review'] != sha(sft.ROOT/'review.json'):
        raise ValueError('Baseline review changed')
    stock_hits = {r['id'] for r in stock if r['ok']} ^ set(read(sft.ROOT/'review.json')['flips']['stock'])
    print_scores(data, review, stock_hits, stock)


def assessments(data):
    for name, arm, _, _, checkpoints in design():
        for n, _ in checkpoints:
            yield f'{name}/{n}', arm, data[name][str(n)]['rows']
    yield 'transfer', '2', data['transfer']
    yield 'memory_transfer', '3', data['memory_transfer']


def print_scores(data, review, stock_hits, stock):
    if set(review['flips']) - {tag for tag, _, _ in assessments(data)}:
        raise ValueError('Unknown review checkpoint')
    for tag, arm, rows in assessments(data):
        target = {r['id'] for r in stock if r['arm'] == arm}
        keys = {r['id'] for r in rows}
        hits = {r['id'] for r in rows if r['ok']}
        changes = review['flips'].get(tag, {})
        if not set(changes) <= keys or not all(changes.values()):
            raise ValueError(f'Invalid adjudication: {tag}')
        corrected = hits ^ set(changes)
        gain, regression = corrected-stock_hits, (stock_hits & keys)-corrected
        loss = pilot.loss([r for r in rows if r['arm']==arm])
        replicate = (len(keys) == len(stock) and not regression
                     and len(target & corrected) > len(target & stock_hits)
                     and loss < pilot.loss([r for r in stock if r['arm'] == arm])
                     and tag not in review.get('block', {}))
        print(tag, 'loss', round(loss, 4), 'target', len(target & corrected),
              'reviewed', len(corrected), '/', len(keys), 'raw', len(hits),
              'gains', sorted(gain), 'regressions', sorted(regression), 'replicate', replicate)


if __name__ == '__main__':
    main()
