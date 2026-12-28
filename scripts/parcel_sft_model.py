"""Local evaluation only. Use the frozen MLX request handler, specializing one task."""
from collections import defaultdict
from hashlib import sha256
from http.server import HTTPServer
import io
import json
from pathlib import Path
import sys

from parcel_sft import CACHE, lab, sft, ev, verify

PRIMARY = CACHE / 'grid/reference/pass-1'


def checkpoint(path=PRIMARY):
    trace = ev.read(path / 'trace.json')
    if (trace['adapter'] != lab.sha(path / 'adapters.safetensors')
            or trace['config'] != lab.sha(path / 'adapter_config.json')):
        raise ValueError('Adapter changed')
    return trace['adapter']


def specialize(model, path):
    """Keep original quantized projections. No merging or changes to the base."""
    from mlx_lm.tuner.utils import load_adapters
    from mlx_lm.tuner.lora import LoRALinear
    checkpoint(path)
    load_adapters(model, str(path))
    model.eval()
    layers = [(module, key, value) for _, module in model.named_modules()
              for key, value in module.items() if isinstance(value, LoRALinear)]
    config = ev.read(path / 'adapter_config.json')
    if not layers or len(layers) != config['num_layers'] * len(config['lora_parameters']['keys']):
        raise ValueError('Unexpected adapter layers')

    def activate(enabled):
        for parent, key, adapted in layers:
            parent[key] = adapted if enabled else adapted.linear
    return activate


def recorded():
    """Optional original stock decisions. Never reuse an adapted-stage reply."""
    archive = lab.ROOT / '.local-planning/pre5'
    files = {'hashes.json': 'd7eb609ebac3299b6643dc48a47206ca3855a96121c7a7d3fbde40b9a158ccd7',
             'proposals.json': '201bc6385d579f4c1ceb5fe54e6d635fdb7e35ee35b2f62e0ee4426aaffb9870'}
    for name, digest in files.items():
        if lab.sha(archive / name) != digest:
            raise ValueError('Stock archive changed')
    hashes, replies = (ev.read(archive / name) for name in files)
    cache = defaultdict(list)
    for key, turns in hashes.items():
        for requests, results in zip(turns, replies[key], strict=True):
            for digest, result in zip(requests, results):
                if isinstance(result, dict) and 'coverage' not in result:
                    if cache[digest] and cache[digest][0] != result:
                        raise ValueError('Conflicting recorded decisions')
                    cache[digest].append(result)
    return cache


def shared_stock(folder):
    cache = defaultdict(list)
    for r in ev.lines(folder / 'fresh-stock/calls.jsonl'):
        if r['source'] != 'stock':
            raise ValueError('Expected live stock trace')
        if 'decision' in r and not r['coverage']:
            cache[r['digest']].append(r['decision'])
    return cache


def serve(folder, mode, port):
    import guide_mlx as guide
    verify()
    cache = recorded() if mode == 'replay' else {}
    path = PRIMARY
    if mode in ('seed73','seed109'):
        path = CACHE / 'grid' / mode / 'pass-1'
        cache = shared_stock(folder.parent)
    model, tok = sft.load(41)
    guide.model, guide.tokenizer = model, tok
    guide.vocab = guide.grammar_tokenizer(tok._tokenizer, lab.MODEL, tok.eos_token_ids)
    adapted = mode != 'stock'
    activate = specialize(model, path) if adapted else None

    class ResearchSelector(guide.Selector):
        def reply(self, body):
            if self.path == '/api/chat':
                if self.structured and body.get('done_reason') == 'stop':
                    self.entry['decision'] = json.loads(body['message']['content'])
                print(json.dumps(self.entry), file=log, flush=True)
            return super().reply(body)

        def do_POST(self):
            size = int(self.headers.get('Content-Length', 0))
            if not 0 < size <= 65536 or self.path != '/api/chat' or self.headers.get('Origin'):
                return self.send_error(403)
            raw = self.rfile.read(size)
            request = json.loads(raw)
            digest = sha256(raw).hexdigest()
            schema = request['format']
            coverage = 'coverage' in schema.get('properties', {})
            if activate:
                activate(coverage)
            reuse = bool(not coverage and schema.get('x-guidance') and cache.get(digest))
            source = 'recorded' if reuse else 'adapted' if adapted and coverage else 'stock'
            self.entry = dict(digest=digest, source=source, coverage=coverage)
            self.structured = bool(schema.get('x-guidance'))
            if reuse:
                return self.reply(dict(model=guide.MINISTRAL, done_reason='stop', total_duration=0,
                                       message=dict(content=json.dumps(cache[digest].pop()))))
            original = self.rfile
            try:
                self.rfile = io.BytesIO(raw)
                super().do_POST()
            finally:
                self.rfile = original

    with (folder / 'calls.jsonl').open('x') as log, HTTPServer(('127.0.0.1', port), ResearchSelector) as server:
        print('Model', checkpoint(path) if adapted else 'stock', flush=True)
        server.serve_forever()


if __name__ == '__main__':
    serve(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]))
