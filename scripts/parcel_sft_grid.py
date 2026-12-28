"""One-factor QLoRA trials on the corrected planner's closed inventory decision."""
import argparse
import gc
import json
import math
from pathlib import Path
import random
import subprocess
import time

from parcel_sft import CACHE, DATA, lab, sft, verify
import ministral_phase6_sweep as sweep


def examples():
    materializer = Path(__file__).with_name('parcel-sft-examples.mjs')
    rows = json.loads(subprocess.check_output(['node', materializer], cwd=lab.ROOT))
    if len({r['id'] for r in rows}) != len(rows) or len({r['user'] for r in rows}) != len(rows):
        raise ValueError('Repeated examples')
    if len({r['prompt'] for r in rows}) != 1 or len({str(r['schema']) for r in rows}) != 1:
        raise ValueError('Expected one decision task')
    return rows


def encode(tok, row):
    target = json.dumps(row['target'], separators=(',', ':'))
    return (row['id'], *lab.encode(tok, row['prompt'], [(row['user'], target)]))


def evaluate(model, tok, vocab, dev, cache, depth, folder):
    import mlx.core as mx
    from mlx_lm import stream_generate
    from mlx_lm.sample_utils import make_sampler
    from llguidance import LLMatcher
    from local_ai_qlora import constrained_logits
    model.eval()
    mx.random.seed(41)
    result = []
    for row in dev:
        states, pos, labels = cache[row['id']]
        loss = sweep.objective(model, states[depth], pos, labels, depth).item()
        messages = [lab.message('system', row['prompt']), lab.message('user', row['user'])]
        grammar = LLMatcher.grammar_from_json_schema(row['schema'])
        output = []
        for part in stream_generate(model, tok, lab.prompt(tok, messages), max_tokens=256,
                                    sampler=make_sampler(temp=0),
                                    logits_processors=[constrained_logits(vocab, grammar)]):
            output.append(part.text)
        if part.finish_reason != 'stop':
            raise ValueError('Incomplete decision')
        answer = json.loads(''.join(output))
        result.append(dict(id=row['id'], answer=answer, loss=loss, tokens=labels.size,
                           ok=answer == row['target']))
    sft.dump(folder / 'validation.json', result)
    print(folder, sum(r['ok'] for r in result), '/', len(dev), flush=True)


def fit(model, tok, vocab, train, dev, features, settings, folder):
    import mlx.core as mx
    import mlx.nn as nn
    import mlx.optimizers as optim
    from mlx.utils import tree_flatten
    from mlx_lm.tuner.utils import linear_to_lora_layers

    config = sweep.configuration(settings)
    depth = settings['depth']
    mx.random.seed(settings['seed'])
    rng = random.Random(settings['seed'])
    model.freeze()
    linear_to_lora_layers(model, depth, config['lora_parameters'])
    params = dict(tree_flatten(model.trainable_parameters()))
    if len(params) != 2 * depth * len(config['lora_parameters']['keys']) or any(
            not name.endswith(('.lora_a', '.lora_b')) for name in params):
        raise ValueError('Unexpected trainable parameters')
    optimizer = optim.Adam(learning_rate=settings['rate'])
    step = nn.value_and_grad(model, lambda net, *batch: sweep.objective(net, *batch, depth))
    trace = []
    mx.reset_peak_memory()
    start = time.perf_counter()
    for epoch in range(1, settings['epochs'] + 1):
        model.train()
        for row in rng.sample(train, len(train)):
            key = row['id']
            states, pos, labels = features[key]
            loss, grads = step(model, states[depth], pos, labels)
            optimizer.update(model, grads)
            mx.eval(model.trainable_parameters(), optimizer.state, loss)
            if not math.isfinite(loss.item()):
                raise ValueError('Nonfinite loss')
            trace.append(dict(id=key, loss=loss.item(), tokens=labels.size))
        dest = folder / f'pass-{epoch}'
        dest.mkdir()
        weights = dest / 'adapters.safetensors'
        mx.save_safetensors(str(weights), dict(tree_flatten(model.trainable_parameters())))
        sft.dump(dest / 'adapter_config.json', config)
        sft.dump(dest / 'trace.json', dict(steps=trace, elapsed=time.perf_counter()-start,
                 peak_bytes=mx.get_peak_memory(), parameters=sum(p.size for p in params.values()),
                 adapter=lab.sha(weights), config=lab.sha(dest / 'adapter_config.json')))
        evaluate(model, tok, vocab, dev, features, depth, dest)


def main(names):
    from mlx_lm import load
    import mlx.core as mx
    from local_ai_qlora import grammar_tokenizer
    baseline = verify()
    rows = examples()
    train = [r for r in rows if r['split'] == 'train']
    dev = [r for r in rows if r['split'] == 'dev']
    if (len(train), len(dev)) != (48, 12):
        raise ValueError('Unexpected family split')
    model, tok = sft.load(41)
    vocab = grammar_tokenizer(tok._tokenizer, lab.MODEL, tok.eos_token_ids)
    model.eval()
    encoded = [encode(tok, row) for row in rows]
    depths = {(sweep.BASE | sweep.VARIANTS.get(n, {}))['depth'] for n in names}
    features = sweep.features(model, encoded, depths)
    checks = sweep.parity(model, encoded, features, depths)
    print('Parity', checks, flush=True)
    del model
    for name in names:
        folder = CACHE / 'grid' / name
        folder.mkdir(parents=True)
        settings = sweep.BASE | sweep.VARIANTS.get(name, {})
        sources = [Path(__file__), Path(sweep.__file__), DATA / 'inventory.json', DATA / 'protocol.md',
                   Path(__file__).with_name('parcel-sft-examples.mjs')]
        sft.dump(folder / 'run.json', dict(baseline=baseline, settings=settings, parity=checks,
                 model=sft.ev.lines(sft.ev.STOCK)[0],
                 sources={str(p.relative_to(lab.ROOT)): lab.sha(p) for p in sources}))
        model, _ = load(str(lab.MODEL), tokenizer_config={'trust_remote_code': False, 'local_files_only': True})
        if name == 'stock':
            evaluate(model, tok, vocab, dev, features, settings['depth'], folder)
        else:
            fit(model, tok, vocab, train, dev, features, settings, folder)
        del model
        gc.collect()
        mx.clear_cache()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('variants', nargs='+', choices=['stock', *sweep.VARIANTS])
    main(parser.parse_args().variants)
