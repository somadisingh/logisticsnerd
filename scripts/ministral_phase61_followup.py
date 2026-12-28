"""Exploratory Phase 6.1 training for turning a deferred check into a specific question."""
import argparse
from pathlib import Path

import ministral_phase61_targeted as t

ROOT = t.ROOT
read, sha = t.ev.read, t.lab.sha
BASE = read(t.PREVIOUS)['models']['refined']


def opening(q, draft):
    return ("A user asks: " + q + "\nProposed check: " + draft +
            "\nAsk the user one short question for the specific fact needed to decide. "
            "If the request already gives that fact, answer directly.")


def response(reply):
    return 'Here is the information: ' + reply + '\nNow answer my original question using that fact.'


def inputs():
    _, cases, *_ = t.inputs()
    cues = read(ROOT / 'drafts.json')
    groups = {}
    for r in t.ev.lines(ROOT / 'train.jsonl'):
        question = opening(r['q'], cues[r['id']])
        for i, (reply, answer) in enumerate(r['branches']):
            groups[f"{r['id']}-{i}"] = [[(question, r['ask']), (response(reply), answer)]]
    return groups, cases


def meta():
    files = [ROOT / 'drafts.json', ROOT / 'followup.md', Path(__file__)]
    return dict(t.manifest(), extra={str(p.relative_to(t.lab.ROOT)): sha(p) for p in files})


def opportunities(baseline_flows, cases):
    """Iterate only over baseline deferrals. References are not used in the messages."""
    probe = dict(answer='?', stop='stop')
    for split in ('legacy', 'development', 'pairs'):
        rows = BASE[split]
        for i, row in enumerate(rows):
            if not row['id'].endswith('.1') or not t.activates(row, probe, 'guarded'):
                continue
            second = row['id'][:-1]+'2'
            follow = {second: rows[i+1]['question']} if i+1 < len(rows) and rows[i+1]['id'] == second else {}
            yield row['id'], row['question'], row, follow
    for case in cases:
        key = case['id']
        record = baseline_flows[key]
        for part in ('opening', 'direct'):
            row = record[part]
            if not t.activates(row, probe, 'guarded'):
                continue
            follow = {key+'.'+p: b[0] for p, b in zip(('a', 'b'), case['branches'])} if part == 'opening' else {}
            yield key+'.'+part, case['q'] if follow else t.complete(case), row, follow


def infer(folder, cases, flows):
    from mlx_lm.tuner.utils import load_adapters
    path = folder / 'specialist'
    trace = read(path / 'trace.json')
    if sha(path/'adapters.safetensors') != trace['adapter'] or sha(path/'adapter_config.json') != trace['config']:
        raise ValueError('Checkpoint changed')
    model, tok = t.sft.load(41)
    model = load_adapters(model, str(path))
    model.eval()
    outputs = {}
    for key, q, old, follow in opportunities(flows, cases):
        history = [t.lab.message('system', t.sft.SYSTEM), t.lab.message('user', opening(q, old['answer']))]
        new = t.predict(model, tok, history)
        outputs[key] = dict(new, id=key)
        if t.activates(old, new, 'guarded'):
            history.append(t.lab.message('assistant', new['answer']))
            for child, fact in follow.items():
                answer = t.predict(model, tok, history+[t.lab.message('user', response(fact))])
                outputs[child] = dict(answer, id=child)
        print(key, 'tested', flush=True)
    t.sft.dump(folder/'outputs.json', outputs)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--evaluate', type=Path, help='Baseline live-flow JSON')
    args = p.parse_args()
    folder = args.folder.resolve()
    if not folder.is_relative_to(t.lab.CACHE.resolve()):
        p.error('Use the research cache')
    groups, cases = inputs()
    if args.evaluate:
        if read(folder/'run.json') != meta():
            raise ValueError('Changed inputs')
        infer(folder, cases, read(args.evaluate))
    else:
        folder.mkdir(parents=True)
        t.sft.dump(folder/'run.json', meta())
        t.train(folder, groups)


if __name__ == '__main__':
    main()
