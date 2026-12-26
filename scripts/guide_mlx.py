"""Loopback-only stock MLX selector for the local guide."""
from copy import deepcopy
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from time import perf_counter_ns

import mlx.core as mx
from llguidance import LLMatcher
from mlx_lm.models.cache import make_prompt_cache
from mlx_lm import load, stream_generate
from mlx_lm.sample_utils import make_sampler

from local_ai_qlora import (MINISTRAL, MINISTRAL_SHARDS, constrained_logits,
                            generation_prompt, grammar_tokenizer)
from ministral_conversation import MODEL, sha


@lru_cache(maxsize=3)
def topic_cache(prefix):
    # Only static system instructions are shared. Questions, catalogs of names,
    # previous turns, plans and results stay outside the cached prefix.
    cache = make_prompt_cache(model)
    model(mx.array([prefix]), cache=cache)
    mx.eval([layer.state for layer in cache])
    return cache


class Selector(BaseHTTPRequestHandler):
    def reply(self, body):
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path != '/api/tags':
            return self.send_error(404)
        self.reply({'models': [{'name': MINISTRAL}]})

    def do_POST(self):
        if self.path != '/api/chat' or self.headers.get('Origin') or self.headers.get_content_type() != 'application/json':
            return self.send_error(403)
        try:
            size = int(self.headers.get('Content-Length', 0))
            if not 0 < size <= 65536:
                return self.send_error(413)
            request = json.loads(self.rfile.read(size))
            if request['model'] != MINISTRAL:
                return self.send_error(400)
            start = perf_counter_ns()
            tokens = generation_prompt(tokenizer, request['messages'])
            budget = min(384, int(request.get('options', {}).get('num_predict', 96)))
            if len(tokens) + budget > 8192:
                return self.send_error(400)
            cache = None
            messages = request['messages']
            if messages[0]['role']=='system' and messages[0]['content'].startswith((
                    'Select the logistics concept', 'You are the semantic planner', 'Audit a proposed analytics')):
                prefix = generation_prompt(tokenizer, messages[:1])
                if tokens[:len(prefix)] == prefix and len(tokens) > len(prefix):
                    cache = deepcopy(topic_cache(tuple(prefix)))
                    tokens = tokens[len(prefix):]
            grammar = LLMatcher.grammar_from_json_schema(request['format'])
            output = []
            for part in stream_generate(model, tokenizer, tokens, max_tokens=budget, sampler=make_sampler(temp=0), prompt_cache=cache,
                                        logits_processors=[constrained_logits(vocab, grammar)]):
                output.append(part.text)
            self.reply({'model': MINISTRAL, 'done_reason': part.finish_reason,
                        'message': {'content': ''.join(output)}, 'total_duration': perf_counter_ns() - start})
        except (ValueError, TypeError, KeyError, IndexError, AttributeError, RuntimeError):
            self.send_error(400, 'Invalid guide request or generation failed')


if __name__ == '__main__':
    if {path.name for path in MODEL.glob('model*.safetensors')} != MINISTRAL_SHARDS.keys():
        raise SystemExit('Expected exactly the two stock MLX shards')
    if any(sha(MODEL / name) != digest for name, digest in MINISTRAL_SHARDS.items()):
        raise SystemExit('Unexpected MLX base weights')
    model, tokenizer = load(str(MODEL), tokenizer_config={'trust_remote_code': False, 'local_files_only': True})
    vocab = grammar_tokenizer(tokenizer._tokenizer, MODEL, tokenizer.eos_token_ids)
    with HTTPServer(('127.0.0.1', int(os.environ['LOGISTICS_GUIDE_OLLAMA_PORT'])), Selector) as server:
        server.serve_forever()
