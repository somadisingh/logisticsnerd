"""Loopback MLX evaluator. Only the output grammar can activate the learned projection."""
from hashlib import sha256
from http.server import HTTPServer
import io
import json
from pathlib import Path
import sys

from parcel5_split_model import stage as original_stage, switcher
from p6r_common import FOLDER, WORK, REPORT, MODES, CANDIDATES, baseline, checkpoint, ev, lab, sft, digest
from p6r_head import project

HISTORY = ('prior', 'everyday', 'regression')
SUITES = ('fresh', *HISTORY)
RUNS = ([('fresh', m) for m in MODES] +
        [(suite, m) for suite in HISTORY for m in CANDIDATES] +
        [('browser', m) for m in MODES])


def stage(schema):
    return 'output' if set(schema.get('properties', {}))=={'output'} else original_stage(schema)


def cache_for(suite, mode, lock):
    if mode=='previous' or suite=='browser':
        return {}
    if suite=='fresh':
        root = FOLDER/'fresh-previous'
        source = root/'calls.jsonl'
        expected = ev.read(root/'verified.json')['calls']
    else:
        source = FOLDER/f'{suite}-replay.json'
        expected = lock['sources'][str(source.relative_to(lab.ROOT))]
    if lab.sha(source)!=expected:
        raise ValueError('Unverified replay file')
    records = ev.lines(source) if suite=='fresh' else ev.read(source)
    cache = {}
    for r in records:
        if 'decision' not in r or r.get('stage')=='output' or 'output' in r['decision']:
            continue
        key = (r['digest'], r['weights'])
        if cache.setdefault(key, r['decision']) != r['decision']:
            raise ValueError('Conflicting decision')
    return cache


def identify(task, mode, lock):
    if task=='coverage':
        return lock['coverage']
    if task=='output' and mode in CANDIDATES:
        return lock['models'][mode]
    return 'stock'


def serve(folder, mode, port):
    import guide_mlx as guide
    import numpy as np

    suite = folder.name.split('-')[0]
    if (suite, mode) not in RUNS or folder!=FOLDER/f'{suite}-{mode}':
        raise ValueError('Unregistered run')
    lock = ev.read(REPORT/'evaluation-lock.json')
    paths = baseline.adapter_paths()
    if checkpoint(paths['coverage'])!=lock['coverage']:
        raise ValueError('Changed 109')
    cache = cache_for(suite, mode, lock)
    guide.model, tok = sft.load(41)
    guide.tokenizer = tok
    guide.vocab = guide.grammar_tokenizer(tok._tokenizer, lab.MODEL, tok.eos_token_ids)
    select = switcher(guide.model, paths)
    net = guide.model.language_model
    original = adapted = net.lm_head
    if mode in CANDIDATES:
        path = WORK/f'{mode}.npz'
        if lab.sha(path)!=lock['models'][mode]:
            raise ValueError('Changed output model')
        adapted = project(original, np.load(path))

    class Selector(guide.Selector):
        def reply(self, body):
            if self.path=='/api/chat':
                if self.structured and body.get('done_reason')=='stop':
                    self.entry['decision'] = json.loads(body['message']['content'])
                self.entry['ns'] = body['total_duration']
                print(json.dumps(self.entry), file=log, flush=True)
            return super().reply(body)

        def do_POST(self):
            size = int(self.headers.get('Content-Length', 0))
            if (self.path!='/api/chat' or self.headers.get('Origin') or not 0<size<=65536
                    or self.headers.get_content_type()!='application/json'):
                return self.send_error(403)
            raw = self.rfile.read(size)
            request = json.loads(raw)
            fingerprint = sha256(raw).hexdigest()
            schema = request['format']
            task = stage(schema)
            weights = identify(task, mode, lock)
            self.structured = bool(schema.get('x-guidance'))
            key = fingerprint, weights
            reuse = task!='output' and self.structured and key in cache
            source = 'recorded' if reuse else 'stock' if weights=='stock' else 'adapted'
            self.entry = dict(digest=fingerprint, stage=task, coverage=task=='coverage',
                              source=source, weights=weights, structured=self.structured)
            if task=='output':
                signature = digest([request['messages'][0]['content'], schema])
                if signature!=lock['output_task']:
                    return self.send_error(400,'Changed output grammar')
                self.entry['task_hash'] = signature
            if reuse:
                return self.reply(dict(model=guide.MINISTRAL, done_reason='stop', total_duration=0,
                                       message=dict(content=json.dumps(cache[key]))))
            original_stream = self.rfile
            try:
                select('coverage' if task=='coverage' else 'stock')
                net.lm_head = adapted if task=='output' else original
                self.rfile = io.BytesIO(raw)
                return super().do_POST()
            finally:
                net.lm_head = original
                select('stock')
                self.rfile = original_stream

    with (folder/'calls.jsonl').open('x') as log, HTTPServer(('127.0.0.1', port), Selector) as server:
        print('Verified', mode, 'replay entries', len(cache), flush=True)
        server.serve_forever()


if __name__=='__main__':
    serve(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]))
