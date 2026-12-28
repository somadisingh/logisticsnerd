"""Locked offline selector. Only the frozen application's typed task chooses an adapter."""
from hashlib import sha256
from http.server import HTTPServer
import io
import json
from pathlib import Path
import sys

from parcel5_context_model import stage, archived, merge, specialize
from parcel5_split_train import (REPORT, WORK, FOLDER, COVERAGE, RELATION, verify, verify_model,
                                 checkpoint, digest, ev, lab, sft, save)

MODES=('stock','coverage','split')
RUNS=[('fresh',m) for m in MODES]+[(s,'split') for s in ('regression','application','browser')]


def route(mode,task):
    if mode not in MODES:
        raise ValueError('Unknown mode')
    if task=='coverage' and mode!='stock':
        return 'coverage'
    if task=='reference_review' and mode=='split':
        return 'reference'
    return 'stock'


def switcher(model,paths):
    """Mount each adapter separately on the same stock projections. Verify exact loaded tensors."""
    import mlx.core as mx
    from mlx.utils import tree_flatten
    handles={}
    for key,path in paths.items():
        handle=specialize(model,path)
        handle(False)
        handles[key]=handle

    def select(key):
        for fn in handles.values():
            fn(False)
        if key!='stock':
            handles[key](True)

    for key in [*paths,'stock',*reversed(paths),'stock']:
        select(key)
        params={n:v for n,v in tree_flatten(model.parameters()) if n.endswith(('.lora_a','.lora_b'))}
        expected=mx.load(str(paths[key]/'adapters.safetensors')) if key!='stock' else {}
        if params.keys()!=expected.keys() or any(not mx.array_equal(v,expected[n]).item() for n,v in params.items()):
            raise ValueError('Adapter isolation failed on '+key)
    return select


def paths_for(mode):
    return {key:path for key,path in [('coverage',COVERAGE),('reference',RELATION)]
            if key in {route(mode,'coverage'),route(mode,'reference_review')}}


def responses(suite,mode):
    if suite=='regression':
        return archived(suite,mode)
    if suite!='fresh' or mode=='stock':
        return {}
    folder=FOLDER/'fresh-stock'
    path=folder/'calls.jsonl'
    if lab.sha(path)!=ev.read(folder/'verified.json')['calls']:
        raise ValueError('Changed stock trace')
    return merge({},ev.lines(path))


def confirm():
    metadata=verify_model()
    if digest(ev.read(REPORT/'checkpoint.json'))!=digest(metadata):
        raise ValueError('Checkpoint changed after training')
    return metadata


def serve(folder,mode,port):
    import guide_mlx as guide
    confirm()
    suite=folder.name.split('-')[0]
    if folder!=FOLDER/f'{suite}-{mode}' or (suite,mode) not in RUNS:
        raise ValueError('Invalid run')
    cache=responses(suite,mode)
    model,tok=sft.load(41)
    guide.model,guide.tokenizer=model,tok
    guide.vocab=guide.grammar_tokenizer(tok._tokenizer,lab.MODEL,tok.eos_token_ids)
    paths=paths_for(mode)
    select=switcher(model,paths)
    weights={k:checkpoint(v) for k,v in paths.items()}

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
            adapter=route(mode,task)
            select(adapter)
            self.structured=bool(schema.get('x-guidance'))
            reuse=task=='stock' and self.structured and fingerprint in cache
            source='recorded' if reuse else 'adapted' if adapter!='stock' else 'stock'
            self.entry=dict(digest=fingerprint,source=source,stage=task,coverage=task=='coverage',
                            weights=weights.get(adapter,'stock'))
            if task!='stock' or 'relation' in schema.get('properties',{}):
                self.entry['input']=json.loads(request['messages'][-1]['content'])
                self.entry['prompt']=request['messages'][0]['content']
                self.entry['schema']=schema
            if reuse:
                return self.reply(dict(model=guide.MINISTRAL,done_reason='stop',total_duration=0,
                                       message=dict(content=json.dumps(cache[fingerprint]))))
            original=self.rfile
            self.rfile=io.BytesIO(raw)
            try:
                return super().do_POST()
            finally:
                self.rfile=original

    with (folder/'calls.jsonl').open('x') as log, HTTPServer(('127.0.0.1',port),Selector) as server:
        print('Loaded and verified',mode,weights,flush=True)
        server.serve_forever()


def direct():
    """Read blind inputs only. The application supplies the same focus to both classifiers."""
    from llguidance import LLMatcher
    from mlx_lm import stream_generate
    from mlx_lm.sample_utils import make_sampler
    from local_ai_qlora import constrained_logits, grammar_tokenizer, generation_prompt
    confirm()
    model,tok=sft.load(41)
    select=switcher(model,paths_for('split'))
    vocab=grammar_tokenizer(tok._tokenizer,lab.MODEL,tok.eos_token_ids)
    spec=ev.read(REPORT/'training.json')[0]
    def infer(adapter,prompt,user,schema):
        select(adapter)
        messages=[lab.message('system',prompt),lab.message('user',user)]
        grammar=LLMatcher.grammar_from_json_schema(schema)
        output=[]
        for part in stream_generate(model,tok,generation_prompt(tok,messages),max_tokens=256,
                             sampler=make_sampler(temp=0),
                             logits_processors=[constrained_logits(vocab,grammar)]):
            output.append(part.text)
        field,=schema['properties']
        answer=json.loads(''.join(output))[field]
        if part.finish_reason!='stop' or answer not in schema['properties'][field]['enum']:
            raise ValueError('Invalid diagnostic answer')
        return answer
    items=ev.read(FOLDER/'blind.json')
    responses=[]
    for row in items:
        focus=infer('stock',row['system'],row['user'],row['schema'])
        user=json.dumps({**json.loads(row['user']),'focus':focus},ensure_ascii=False,separators=(',',':'))
        outputs={m:infer(route(m,'reference_review'),spec['prompt'],user,spec['schema'])
                 for m in ('stock','split')}
        responses.append(dict(id=row['id'],focus=focus,**outputs))
        print(f'Direct {len(responses)}/{len(items)}',flush=True)
    save(WORK/'direct-predictions.json',responses)
    confirm()


if __name__=='__main__':
    if sys.argv[1]=='direct':
        direct()
    else:
        serve(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3]))
