"""Controlled Phase 6 clarification trials. Local MLX only, no product integration."""
import argparse
import gc
import math
from pathlib import Path
import random
from time import perf_counter

import ministral_phase6 as sft

BASE = dict(rank=8, depth=8, rate=2e-5, dropout=0., mlp=False, seed=41, epochs=1)
VARIANTS = {
    'reference': dict(epochs=3),
    'rank4': dict(rank=4), 'rank16': dict(rank=16), 'rank32': dict(rank=32),
    'last4': dict(depth=4), 'last16': dict(depth=16), 'all34': dict(depth=34),
    'slow': dict(rate=5e-6), 'fast': dict(rate=5e-5),
    'drop05': dict(dropout=.05), 'drop10': dict(dropout=.1),
    'down': dict(mlp=True),
    'seed73': dict(seed=73), 'seed109': dict(seed=109),
}
SIZE = 48


def configuration(settings):
    keys = list(sft.lab.CONFIG['lora_parameters']['keys'])
    if settings['mlp']:
        keys.append('mlp.down_proj')
    return dict(fine_tune_type='lora', num_layers=settings['depth'],
                lora_parameters=dict(rank=settings['rank'], dropout=settings['dropout'],
                                     keys=keys, scale=8.0))


def screen(valid):
    return {'2': valid['2'], '5': {'claim': valid['5']['claim']}}


def features(model, encoded, depths):
    """Compute each requested frozen prefix once. No adapter is installed here."""
    import mlx.core as mx
    from mlx_lm.models.base import create_attention_mask
    if len(model.layers) != 34 or any(layer.use_sliding for layer in model.layers):
        raise ValueError('Unexpected layer layout')
    result = {}
    for key, ids, mask in encoded:
        tokens = mx.array([ids[:-1]])
        positions = mx.array([i for i, keep in enumerate(mask[1:]) if keep])
        labels = mx.array([ids[1:]])[:, positions]
        hidden = model.language_model.model.embed_tokens(tokens)
        causal = create_attention_mask(hidden)
        states = {}
        for index, layer in enumerate(model.layers):
            depth = 34 - index
            if depth in depths:
                states[depth] = hidden
                if depth == min(depths):
                    break
            hidden = layer(hidden, mask=causal)
        mx.eval(states, labels)
        result[key] = states, positions, labels
    return result


def objective(model, hidden, positions, labels, depth):
    import mlx.core as mx
    import mlx.nn as nn
    from mlx_lm.models.base import create_attention_mask
    mask = create_attention_mask(hidden)
    for layer in model.layers[-depth:]:
        hidden = layer(hidden, mask=mask)
    normalized = model.language_model.model.norm(hidden[:, positions])
    logits = model.language_model.lm_head(normalized)
    return nn.losses.cross_entropy(logits, labels).astype(mx.float32).mean()


def parity(model, encoded, cache, depths):
    """Check the optimized objective against full forward passes before updates."""
    import mlx.core as mx
    import mlx.nn as nn
    checks = {}
    for key, ids, mask in (encoded[0], max(encoded, key=lambda r: len(r[1]))):
        loss = nn.losses.cross_entropy(model(mx.array([ids[:-1]])),
                                       mx.array([ids[1:]])).astype(mx.float32)
        reference = ((loss * mx.array([mask[1:]])).sum() / sum(mask)).item()
        states, positions, labels = cache[key]
        errors = {str(d): abs(objective(model, states[d], positions, labels, d).item()-reference)
                  for d in sorted(depths)}
        if any(not math.isfinite(diff) or diff > .001 for diff in errors.values()):
            raise ValueError(f'Frozen prefix or masking mismatch: {errors}')
        checks[key] = errors
    return checks


def fit(model, tokenizer, settings, cache, examples, valid, folder):
    import mlx.core as mx
    import mlx.nn as nn
    import mlx.optimizers as optim
    from mlx.utils import tree_flatten
    from mlx_lm.tuner.utils import linear_to_lora_layers
    config = configuration(settings)
    depth = settings['depth']
    mx.random.seed(settings['seed'])
    rng = random.Random(settings['seed'])
    model.freeze()
    linear_to_lora_layers(model, depth, config['lora_parameters'])
    params = dict(tree_flatten(model.trainable_parameters()))
    expected = 2 * depth * len(config['lora_parameters']['keys'])
    if len(params) != expected or any(not name.endswith(('.lora_a', '.lora_b')) for name in params):
        raise ValueError('Unexpected trainable parameters')
    optimizer = optim.Adam(learning_rate=settings['rate'])
    step = nn.value_and_grad(model, lambda net, *batch: objective(net, *batch, depth))
    started = perf_counter()
    trace = []
    mx.reset_peak_memory()
    for epoch in range(1, 1+settings['epochs']):
        model.train()
        for key, _ in rng.sample(examples, len(examples)):
            states, positions, labels = cache[key]
            loss, grads = step(model, states[depth], positions, labels)
            optimizer.update(model, grads)
            mx.eval(model.trainable_parameters(), optimizer.state, loss)
            if not math.isfinite(loss.item()):
                raise ValueError('Non-finite objective')
            trace.append(dict(id=key, epoch=epoch, tokens=labels.size, loss=loss.item()))
            if len(trace) % 12 == 0:
                print(folder.name, len(trace), round(loss.item(), 4), flush=True)
        checkpoint = folder / f'pass-{epoch}'
        checkpoint.mkdir()
        weights = checkpoint / 'adapters.safetensors'
        mx.save_safetensors(str(weights), dict(tree_flatten(model.trainable_parameters())))
        sft.dump(checkpoint / 'adapter_config.json', config)
        sft.dump(checkpoint / 'trace.json', dict(steps=trace, settings=settings,
                 parameters=sum(p.size for p in params.values()), peak_bytes=mx.get_peak_memory(),
                 elapsed=round(perf_counter()-started, 2), adapter=sft.lab.sha(weights),
                 config=sft.lab.sha(checkpoint / 'adapter_config.json')))
        sft.measure(model, tokenizer, screen(valid), checkpoint / 'validation.json')


def main():
    from mlx_lm import load
    import mlx.core as mx
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('variants', nargs='+', choices=VARIANTS)
    args = parser.parse_args()
    folder = args.directory.resolve()
    if not folder.is_relative_to(sft.lab.CACHE.resolve()):
        parser.error('Run under the local research cache')
    batches, valid = sft.inputs()
    examples = sft.sample(batches, '2', SIZE)
    model, tokenizer = sft.load(41)
    model.eval()
    encoded = [(key, *sft.lab.encode(tokenizer, sft.SYSTEM, turns)) for key, turns in examples]
    depths = {(BASE | VARIANTS[name])['depth'] for name in args.variants}
    cache = features(model, encoded, depths)
    checks = parity(model, encoded, cache, depths)
    print('Prefix checks', checks, flush=True)
    del model
    for name in args.variants:
        trial = folder / name
        trial.mkdir(parents=True)
        settings = BASE | VARIANTS[name]
        sft.dump(trial / 'run.json', dict(settings=settings, parity=checks,
                 script=sft.lab.sha(Path(__file__)), pilot=sft.lab.sha(Path(sft.__file__)),
                 validation=sft.lab.sha(sft.VALID), seed_manifest=sft.lab.sha(sft.pool.seed.ROOT / 'manifest.json'),
                 expansion_manifest=sft.lab.sha(sft.pool.ROOT / 'manifest.json'),
                 model=sft.ev.lines(sft.ev.STOCK)[0]))
        # Fresh model objects and optimizer for every variant, sharing only frozen features.
        model, _ = load(str(sft.lab.MODEL), tokenizer_config={'trust_remote_code': False,
                                                             'local_files_only': True})
        fit(model, tokenizer, settings, cache, examples, valid, trial)
        del model
        gc.collect()
        mx.clear_cache()


if __name__ == '__main__':
    main()
