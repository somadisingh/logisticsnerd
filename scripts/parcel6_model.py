"""Local Phase 6 runner. No examples, scores or case-dependent selection."""
from hashlib import sha256
from http.server import HTTPServer
import io
import json
from pathlib import Path
import sys

from parcel5_split_model import stage, route, switcher
from parcel5_split_train import RELATION
from parcel6_train import ARMS, REPORT, WORK, baseline, checkpoint, ev, lab, sft

FOLDER = WORK / 'evaluation'
CONTROL = 'previous'
RUNS = ([('fresh', mode) for mode in (CONTROL, *ARMS, 'split')]
        + [(suite, mode) for suite in ('everyday', 'regression') for mode in ARMS]
        + [('browser', mode) for mode in (CONTROL, *ARMS)])


def paths_for(mode, control):
    if mode == 'split':
        return dict(coverage=control, reference=RELATION)
    if mode == CONTROL:
        return dict(coverage=control)
    if mode in ARMS:
        return dict(coverage=WORK/mode)
    raise ValueError('Unknown adapter')


def selector_mode(mode):
    if mode not in (CONTROL, *ARMS, 'split'):
        raise ValueError('Unknown mode')
    return 'split' if mode == 'split' else 'coverage'


def stock_cache(suite, mode):
    """Only exact unadapted structured calls are eligible. No final answers."""
    if suite == 'browser' or mode == CONTROL:
        return {}
    if suite == 'fresh':
        source = FOLDER/f'fresh-{CONTROL}'
        file = source/'calls.jsonl'
        expected = ev.read(source/'verified.json')['calls']
    else:
        file = FOLDER/f'{suite}-stock.jsonl'
        expected = ev.read(REPORT/'evaluation-lock.json')['sources'][str(file.relative_to(lab.ROOT))]
    if lab.sha(file) != expected:
        raise ValueError('Changed comparison calls')
    cache = {}
    for row in ev.lines(file):
        if row.get('stage') != 'stock' or row.get('weights') != 'stock' or 'decision' not in row:
            continue
        result = row['decision']
        if 'coverage' in result or cache.setdefault(row['digest'], result) != result:
            raise ValueError('Conflicting stock decisions')
    return cache


def serve(folder, mode, port):
    import guide_mlx as guide

    suite = folder.name.split('-')[0]
    if (suite, mode) not in RUNS or folder != FOLDER/f'{suite}-{mode}':
        raise ValueError('Unregistered run')
    paths = paths_for(mode, baseline.adapter_paths()['coverage'])
    weights = {k: checkpoint(p) for k, p in paths.items()}
    lock = ev.read(REPORT/'evaluation-lock.json')
    if weights != lock['weights'][mode]:
        raise ValueError('Model fingerprint mismatch')
    cache = stock_cache(suite, mode)
    guide.model, guide.tokenizer = sft.load(41)
    tok = guide.tokenizer
    guide.vocab = guide.grammar_tokenizer(tok._tokenizer, lab.MODEL, tok.eos_token_ids)
    select = switcher(guide.model, paths)

    class Selector(guide.Selector):
        def reply(self, body):
            if self.path == '/api/chat':
                if self.structured and body.get('done_reason') == 'stop':
                    self.entry['decision'] = json.loads(body['message']['content'])
                self.entry['ns'] = body['total_duration']
                print(json.dumps(self.entry), file=log, flush=True)
            return super().reply(body)

        def do_POST(self):
            size = int(self.headers.get('Content-Length', 0))
            if (self.path != '/api/chat' or self.headers.get('Origin') or not 0 < size <= 65536
                    or self.headers.get_content_type() != 'application/json'):
                return self.send_error(403)
            raw = self.rfile.read(size)
            request = json.loads(raw)
            fingerprint = sha256(raw).hexdigest()
            schema = request['format']
            task = stage(schema)
            adapter = route(selector_mode(mode), task)
            self.structured = bool(schema.get('x-guidance'))
            reuse = task == 'stock' and self.structured and fingerprint in cache
            source = 'recorded' if reuse else 'stock' if adapter == 'stock' else 'adapted'
            self.entry = dict(digest=fingerprint, stage=task, coverage=task == 'coverage',
                              source=source, weights=weights.get(adapter, 'stock'))
            if task != 'stock' or 'relation' in schema.get('properties', {}):
                self.entry.update(prompt=request['messages'][0]['content'], schema=schema)
            if reuse:
                return self.reply(dict(model=guide.MINISTRAL, done_reason='stop', total_duration=0,
                                       message=dict(content=json.dumps(cache[fingerprint]))))
            original = self.rfile
            try:
                select(adapter)
                self.rfile = io.BytesIO(raw)
                return super().do_POST()
            finally:
                select('stock')
                self.rfile = original

    with (folder/'calls.jsonl').open('x') as log, HTTPServer(('127.0.0.1', port), Selector) as server:
        print('Verified', mode, weights, flush=True)
        server.serve_forever()


if __name__ == '__main__':
    serve(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]))
