"""Offline Phase 6 adapter screen. Every arm starts from the frozen MLX model."""
import argparse
import json
import math
from pathlib import Path
import random
import re
from time import perf_counter

import ministral_conversation as lab
import ministral_eval as ev
import ministral_phase5_expansion as pool

ROOT = lab.CASES / 'phase-6'
SYSTEM = (lab.CASES / 'coach.txt').read_text().strip()
CATEGORIES = {'1': ['beginner', 'education', 'workflow'], '2': ['clarification'],
              '3': ['memory', 'mixed'], '4': ['arithmetic'], '5': ['unsupported', 'recovery']}
VALID = ROOT / 'validation.json'


def inputs():
    batches = pool.audit()
    valid = ev.read(VALID)
    questions = [q for batch in batches for group in batch.values()
                 for turns in group.values() for q, _ in turns]
    ev.check_splits({'validation': {k: {name: [turn[:2] for turn in turns]
                                        for name, turns in cases.items()}
                                     for k, cases in valid.items()}},
                    questions + list(pool.seed.protected()))
    return batches, valid


def passed(answer, stop, patterns):
    return stop == 'stop' and all(re.search(p, answer.strip(), re.I | re.S) for p in patterns)


def measure(model, tokenizer, valid, path):
    import mlx.core as mx
    import mlx.nn as nn
    from mlx_lm import stream_generate
    from mlx_lm.sample_utils import make_sampler
    model.eval()
    rows = []
    for arm, cases in valid.items():
        for key, turns in cases.items():
            history = [lab.message('system', SYSTEM)]
            for i, (q, target, patterns) in enumerate(turns):
                # Reference history for loss only. Generation uses model history.
                ids, mask = lab.encode(tokenizer, SYSTEM, [t[:2] for t in turns[:i+1]])
                length = len(tokenizer.encode(target, add_special_tokens=False)) + 1
                if not all(mask[-length:]) or mask[-length-1]:
                    raise ValueError('Incorrect reference span')
                logits = model(mx.array([ids[:-1]]))[:, -length:]
                loss = nn.losses.cross_entropy(logits, mx.array([ids[-length:]])).astype(mx.float32).mean().item()
                if not math.isfinite(loss):
                    raise ValueError('Non-finite validation loss')
                history.append(lab.message('user', q))
                tokens = lab.prompt(tokenizer, history)
                parts = []
                for response in stream_generate(model, tokenizer, tokens, max_tokens=lab.BUDGET,
                                                  sampler=make_sampler(temp=0.0)):
                    parts.append(response.text)
                answer = ''.join(parts)
                history.append(lab.message('assistant', answer))
                stop = response.finish_reason
                rows.append(dict(id=f'{key}.{i+1}', arm=arm, question=q, answer=answer, stop=stop,
                                 loss=loss, tokens=length, ok=passed(answer, stop, patterns)))
    dump(path, rows)
    print(path, sum(r['ok'] for r in rows), '/', len(rows), flush=True)


def dump(path, data):
    with path.open('x') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')


def load(seed):
    config = ev.lines(ev.STOCK)[0]
    if config['prompt'] != SYSTEM or ev.read(lab.MODEL / 'config.json')['quantization']['bits'] != 4:
        raise ValueError('Unexpected Coach prompt or quantization')
    return ev.load_stock(dict(config, seed=seed))


def sample(batches, arm, limit):
    """Cycle categories and scenario families before taking additional variants."""
    rng = random.Random(61)
    queues = []
    for category in CATEGORIES[arm]:
        families = {}
        for batch in batches:
            for key, turns in batch[category].items():
                families.setdefault(key.rsplit('-', 1)[0], []).append((key, turns))
        for family in families.values():
            rng.shuffle(family)
        queue = []
        while families:
            for name in rng.sample(list(families), len(families)):
                queue.append(families[name].pop())
                if not families[name]:
                    del families[name]
        queues.append(queue)
    selected = []
    while any(queues):
        for queue in queues:
            if queue:
                selected.append(queue.pop(0))
                if len(selected) == limit:
                    return selected
    if limit:
        raise ValueError('Requested more examples than the arm contains')
    return selected


def train(model, tokenizer, examples, valid, folder, args):
    import mlx.core as mx
    import mlx.nn as nn
    import mlx.optimizers as optim
    from mlx.utils import tree_flatten
    from mlx_lm.tuner.utils import linear_to_lora_layers
    from mlx_lm.tuner.trainer import grad_checkpoint

    config = dict(fine_tune_type='lora', num_layers=args.layers,
                  lora_parameters=dict(rank=args.rank, scale=8.0, dropout=args.dropout,
                                       keys=lab.CONFIG['lora_parameters']['keys']))
    batches = [(key, *lab.encode(tokenizer, SYSTEM, turns)) for key, turns in examples]
    model.freeze()
    mx.random.seed(args.seed)
    linear_to_lora_layers(model, args.layers, config['lora_parameters'])
    params = dict(tree_flatten(model.trainable_parameters()))
    if len(params) != 6*args.layers or any(not k.endswith(('.lora_a', '.lora_b')) for k in params):
        raise ValueError('Unexpected trainable weights')
    grad_checkpoint(model.layers[0])
    optimizer = optim.Adam(learning_rate=args.rate)

    def loss(net, tokens, mask):
        logits = net(tokens[:, :-1])
        ce = nn.losses.cross_entropy(logits, tokens[:, 1:]).astype(mx.float32)
        return (ce * mask[:, 1:]).sum() / mask.sum()

    step = nn.value_and_grad(model, loss)
    rng = random.Random(args.seed)
    trace = []
    started = perf_counter()
    for epoch in range(args.epochs):
        model.train()
        for i, (key, ids, mask) in enumerate(rng.sample(batches, len(batches)), 1):
            value, gradients = step(model, mx.array([ids]), mx.array([mask]))
            optimizer.update(model, gradients)
            mx.eval(model.trainable_parameters(), optimizer.state, value)
            if not math.isfinite(value.item()):
                raise ValueError('Non-finite loss')
            trace.append(dict(epoch=epoch+1, id=key, tokens=sum(mask), loss=value.item()))
            print(args.arm, len(trace), key, round(value.item(), 3), flush=True)
            if i not in (len(batches)//2, len(batches)):
                continue
            checkpoint = folder / f'step-{len(trace)}'
            checkpoint.mkdir()
            weights = checkpoint / 'adapters.safetensors'
            mx.save_safetensors(str(weights), dict(tree_flatten(model.trainable_parameters())))
            dump(checkpoint / 'adapter_config.json', config)
            dump(checkpoint / 'trace.json', dict(steps=trace, adapter=lab.sha(weights),
                 config=lab.sha(checkpoint / 'adapter_config.json'),
                 parameters=sum(p.size for p in params.values()), peak_bytes=mx.get_peak_memory(),
                 elapsed=round(perf_counter()-started, 2)))
            subset = valid if i == len(batches) else {args.arm: valid[args.arm]}
            measure(model, tokenizer, subset, checkpoint / 'validation.json')
            model.train()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('arm', choices=['stock', *CATEGORIES])
    parser.add_argument('--limit', type=int, default=24, help='0 uses every example for the arm')
    parser.add_argument('--rank', type=int, choices=[4, 8, 16, 32], default=8)
    parser.add_argument('--layers', type=int, choices=[4, 8, 16, 34], default=8)
    parser.add_argument('--dropout', type=float, default=0.)
    parser.add_argument('--rate', type=float, default=2e-5)
    parser.add_argument('--epochs', type=int, choices=[1, 2, 3], default=1)
    parser.add_argument('--seed', type=int, default=41)
    args = parser.parse_args()
    if not 5e-6 <= args.rate <= 5e-5 or not 0 <= args.dropout <= .1 or args.limit < 0:
        parser.error('Outside Phase 6 bounds')
    folder = args.directory.resolve() / args.arm
    if not folder.is_relative_to(lab.CACHE.resolve()):
        parser.error('Only use the private local research cache')
    batches, valid = inputs()
    folder.mkdir(parents=True)
    dump(folder / 'run.json', dict(settings={k: v for k, v in vars(args).items() if k != 'directory'},
         model=ev.lines(ev.STOCK)[0], seed_manifest=lab.sha(pool.seed.ROOT / 'manifest.json'),
         expansion_manifest=lab.sha(pool.ROOT / 'manifest.json'), validation=lab.sha(VALID),
         script=lab.sha(Path(__file__))))
    model, tokenizer = load(args.seed)
    if args.arm == 'stock':
        measure(model, tokenizer, valid, folder / 'validation.json')
    else:
        train(model, tokenizer, sample(batches, args.arm, args.limit), valid, folder, args)


if __name__ == '__main__':
    main()
