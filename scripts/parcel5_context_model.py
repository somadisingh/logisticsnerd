"""Local trial endpoint. Route by frozen task grammar only, never by question text or output."""
from hashlib import sha256
from http.server import HTTPServer
import io
import json
from pathlib import Path
import sys

from parcel_sft import verify
from parcel_sft_model import specialize, checkpoint
from parcel16_model import merge, responses as archived
from parcel_dialogue_train import PATHS as PREVIOUS, ROOT, SEEDS, ev, lab, sft

FOLDER=ROOT.parent/'parcel-sft16-context'/'evaluation'
OLD={f'both{s}':PREVIOUS[f'both{s}'] for s in SEEDS}
NEW={f'joint{s}':FOLDER.parent/'joint'/str(s) for s in SEEDS}
PATHS={**OLD,**NEW}


def stage(schema):
    fields=schema.get('properties',{})
    if 'coverage' in fields:
        return 'coverage'
    if set(fields)=={'relation'} and fields['relation'].get('enum')==['continuation','independent','ambiguous']:
        return 'reference_review'
    return 'stock'


def adapted(mode,task):
    return (mode in PATHS and task=='coverage') or (mode in NEW and task=='reference_review')


def responses(suite,mode):
    if suite=='regression':
        return archived(suite,mode)
    if suite!='fresh' or mode=='stock':
        return {}
    folder=FOLDER/'fresh-stock'
    path=folder/'calls.jsonl'
    if lab.sha(path)!=ev.read(folder/'verified.json')['calls']:
        raise ValueError('Changed frozen responses')
    return merge({},ev.lines(path))


def serve(folder,mode,port):
    import guide_mlx as guide
    verify()
    suite=folder.name.split('-')[0]
    if folder!=FOLDER/f'{suite}-{mode}' or mode not in (*PATHS,'stock'):
        raise ValueError('Unknown run')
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
            request=json.loads(raw)
            fingerprint=sha256(raw).hexdigest()
            schema=request['format']
            task=stage(schema)
            live=adapted(mode,task)
            if activate:
                activate(live)
            self.structured=bool(schema.get('x-guidance'))
            reuse=not live and self.structured and fingerprint in cache
            source='recorded' if reuse else 'adapted' if live else 'stock'
            self.entry=dict(digest=fingerprint,source=source,stage=task,coverage=task=='coverage')
            if task!='stock' or 'relation' in schema.get('properties',{}):
                self.entry['input']=json.loads(request['messages'][-1]['content'])
                self.entry['prompt']=request['messages'][0]['content']
                self.entry['schema']=schema
            if reuse:
                return self.reply(dict(model=guide.MINISTRAL,done_reason='stop',total_duration=0,
                                       message=dict(content=json.dumps(cache[fingerprint]))))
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
