"""Local-only Phase 5 experiment server. Stock decisions can never substitute for coverage."""
from hashlib import sha256
from http.server import HTTPServer
import io
import json
from pathlib import Path
import sys

from parcel_sft import verify
from parcel_sft_model import specialize
from parcel16_model import merge, responses as archived
from parcel_dialogue_train import ROOT, PATHS, PRIMARY, checkpoint, ev, lab, sft

FOLDER=ROOT/'evaluation'


def responses(suite,mode):
    if suite=='regression':
        return archived(suite,mode)
    if suite!='fresh' or mode=='stock':
        return {}
    folder=FOLDER/'fresh-stock'
    path=folder/'calls.jsonl'
    if lab.sha(path)!=ev.read(folder/'verified.json')['calls']:
        raise ValueError('Stock transcript changed')
    return merge({},ev.lines(path))


def serve(folder,mode,port):
    import guide_mlx as guide
    verify()
    suite=folder.name.split('-')[0]
    if folder!=FOLDER/f'{suite}-{mode}' or mode not in (*PATHS,'stock'):
        raise ValueError('Unexpected run')
    cache=responses(suite,mode)
    model,tok=sft.load(41)
    guide.model,guide.tokenizer=model,tok
    guide.vocab=guide.grammar_tokenizer(tok._tokenizer,lab.MODEL,tok.eos_token_ids)
    activate=None if mode=='stock' else specialize(model,PATHS[mode])

    class Selector(guide.Selector):
        def reply(self,body):
            if self.path=='/api/chat':
                if self.structured and body.get('done_reason')=='stop':
                    self.entry['decision']=json.loads(body['message']['content'])
                print(json.dumps(self.entry),file=log,flush=True)
            return super().reply(body)

        def do_POST(self):
            size=int(self.headers.get('Content-Length',0))
            if self.path!='/api/chat' or not 0<size<=65536 or self.headers.get('Origin'):
                return self.send_error(403)
            raw=self.rfile.read(size)
            digest=sha256(raw).hexdigest()
            request=json.loads(raw)
            schema=request['format']
            coverage='coverage' in schema.get('properties',{})
            if activate:
                activate(coverage)
            self.structured=bool(schema.get('x-guidance'))
            reuse=not coverage and self.structured and digest in cache
            source='recorded' if reuse else 'adapted' if activate and coverage else 'stock'
            self.entry=dict(digest=digest,source=source,coverage=coverage)
            if coverage:
                self.entry['input']=json.loads(request['messages'][-1]['content'])
            if reuse:
                return self.reply(dict(model=guide.MINISTRAL,done_reason='stop',total_duration=0,
                                       message=dict(content=json.dumps(cache[digest]))))
            original=self.rfile
            try:
                self.rfile=io.BytesIO(raw)
                return super().do_POST()
            finally:
                self.rfile=original

    with (folder/'calls.jsonl').open('x') as log, HTTPServer(('127.0.0.1',port),Selector) as server:
        print('Model',checkpoint(PATHS[mode]) if activate else 'stock',flush=True)
        server.serve_forever()


if __name__=='__main__':
    serve(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3]))
