"""Learned vocabulary-row residual for a single existing decoder grammar."""
import json
from os.path import commonprefix

from p6r_common import lab


def label_prefix(tok, prompt, user, options):
    messages = [lab.message('system', prompt), lab.message('user', user)]
    context = lab.prompt(tok, messages)
    completions = []
    for label in options:
        raw = json.dumps({'output': label}, separators=(',', ':'))
        ids = lab.prompt(tok, messages + [lab.message('assistant', raw)])
        if ids[:len(context)] != context or ids[-1] not in tok.eos_token_ids:
            raise ValueError('Changed chat template')
        completions.append(ids[len(context):])
    prefix = commonprefix(completions)
    ids = [tokens[len(prefix)] for tokens in completions]
    if not prefix or len(ids) != len(set(ids)):
        raise ValueError('Legal choices lack unique branching tokens')
    return prefix, ids


def project(original, state):
    import mlx.core as mx
    import mlx.nn as nn

    class Projection(nn.Module):
        def __init__(self):
            super().__init__()
            self.base = original
            self.center = mx.array(state['center'])
            self.scale = mx.array(state['scale'])
            self.weights = mx.array(state['weights'])
            self.tokens = mx.array(state['tokens'])
            self.freeze()

        def __call__(self, x):
            logits = self.base(x)
            features = (x.astype(mx.float32) - self.center) / self.scale
            delta = features @ self.weights[:-1] + self.weights[-1]
            delta = delta - delta.mean(axis=-1, keepdims=True)
            logits[..., self.tokens] = (logits[..., self.tokens] + delta).astype(logits.dtype)
            return logits

    return Projection()
