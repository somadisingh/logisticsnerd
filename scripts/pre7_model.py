"""Research-only MLX server. Training data and evaluation grades are absent."""
from hashlib import sha256
from http.server import HTTPServer
import io
import json
from pathlib import Path
import sys

from parcel5_split_model import switcher
from p6r_head import project
from p6r_model import stage as existing_stage
from pre7_common import (FOLDER,REPORT,WORK,TASKS,ORIGINAL,baseline,checkpoint,digest,
                         ev,lab,sft)

MODE = 'extension'


def identify(prompt_hash,schema,signatures):
    task = next((t for t in TASKS if signatures[t]==prompt_hash),None)
    if task is None:
        return existing_stage(schema)
    props = schema.get('properties',{})
    if (task=='duration' and (not props or not all(f.get('enum')==['lookback','transit'] for f in props.values()))
            or task=='relation' and existing_stage(schema)!='reference_review'
            or task=='verify' and set(props)!={'missing','verdict'}
            or task=='plan' and (not schema.get('anyOf') or any('measure' not in b['properties'] for b in schema['anyOf']))):
        raise ValueError('Unexpected task schema')
    return task


def replay(suite,lock):
    path = FOLDER/f'{suite}-replay.json'
    if lab.sha(path)!=lock['sources'][str(path.relative_to(lab.ROOT))]:
        raise ValueError('Changed control requests')
    cache = {}
    for c in ev.read(path):
        key = c['digest'],c['weights']
        if cache.setdefault(key,c['decision'])!=c['decision']:
            raise ValueError('Ambiguous control replay')
    return cache


def serve(folder,mode,port):
    import guide_mlx as guide
    import numpy as np
    lock = ev.read(REPORT/'evaluation-lock.json')
    suite = folder.name.split('-')[0]
    if mode!=MODE or suite not in lock['panels'] or folder!=FOLDER/f'{suite}-{mode}':
        raise ValueError('Unregistered application run')
    cache = replay(suite,lock)
    paths = baseline.adapter_paths()
    if checkpoint(paths['coverage'])!=lock['weights']['coverage']:
        raise ValueError('Wrong 109')
    guide.model,tok = sft.load(41)
    guide.tokenizer = tok
    guide.vocab = guide.grammar_tokenizer(tok._tokenizer,lab.MODEL,tok.eos_token_ids)
    select = switcher(guide.model,paths)
    net = guide.model.language_model
    original = net.lm_head
    heads = {}
    for task in ['output',*lock['admitted']]:
        file = ORIGINAL if task=='output' else WORK/f'{task}-model.npz'
        if lab.sha(file)!=lock['weights'][task]:
            raise ValueError('Unexpected weights '+task)
        with np.load(file) as loaded:
            heads[task] = project(original,dict(loaded))

    class Selector(guide.Selector):
        def reply(self,body):
            if self.path=='/api/chat':
                if self.entry['structured'] and body.get('done_reason')=='stop':
                    self.entry['decision'] = json.loads(body['message']['content'])
                self.entry['ns'] = body['total_duration']
                print(json.dumps(self.entry),file=log,flush=True)
            return super().reply(body)

        def do_POST(self):
            size = int(self.headers.get('Content-Length',0))
            if (self.path!='/api/chat' or self.headers.get('Origin') or not 0<size<=65536
                    or self.headers.get_content_type()!='application/json'):
                return self.send_error(403)
            raw = self.rfile.read(size)
            request = json.loads(raw)
            schema = request['format']
            prompt = request['messages'][0]['content']
            signature = digest(prompt)
            task = identify(signature,schema,lock['prompts'])
            if task=='output' and digest([prompt,schema])!=lock['output_task']:
                return self.send_error(400,'Output task mismatch')
            fingerprint = sha256(raw).hexdigest()
            weights = lock['weights'].get(task,'stock')
            key = (fingerprint,weights)
            structured = bool(schema.get('x-guidance'))
            reuse = structured and task not in lock['admitted'] and key in cache
            self.entry = dict(digest=fingerprint,stage=task,prompt_hash=signature,
                    coverage=task=='coverage',structured=structured,weights=weights,
                    source='recorded' if reuse else 'stock' if weights=='stock' else 'adapted')
            if task in TASKS:
                self.entry['schema'] = schema
            if reuse:
                return self.reply(dict(model=guide.MINISTRAL,done_reason='stop',total_duration=0,
                                       message=dict(content=json.dumps(cache[key]))))
            stream = self.rfile
            try:
                select('coverage' if task=='coverage' else 'stock')
                net.lm_head = heads.get(task,original)
                self.rfile = io.BytesIO(raw)
                return super().do_POST()
            finally:
                net.lm_head = original
                select('stock')
                self.rfile = stream

    with (folder/'calls.jsonl').open('x') as log,HTTPServer(('127.0.0.1',port),Selector) as server:
        print('Verified pre7',lock['admitted'],flush=True)
        server.serve_forever()


if __name__=='__main__':
    serve(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3]))
