"""Rebuild a prior control from scratch and compare logical tensors, step losses and order."""
import gc
from pathlib import Path

from parcel_dialogue_train import (CONFIG, DATA, ROOT, PATHS, SEEDS, dataset, encode, ev, examples,
                                   fit, lab, sft, sweep, checkpoint)


def compare():
    import mlx.core as mx
    from mlx_lm import load
    from local_ai_qlora import grammar_tokenizer

    seed=SEEDS[0]
    # A distinct destination keeps the historical off control immutable.
    arm='replication'
    dest=ROOT/arm/str(seed)
    PATHS[f'{arm}{seed}']=dest
    original=PATHS[f'base{seed}']
    rows=dataset('base')
    dev=[r for r in examples() if r['split']=='dev']
    if not (dest/'validation.json').exists():
        model,tok=sft.load(41)
        model.eval()
        vocab=grammar_tokenizer(tok._tokenizer,lab.MODEL,tok.eos_token_ids)
        encoded=[encode(tok,r) for r in rows+dev]
        depths={CONFIG['depth']}
        cache=sweep.features(model,encoded,depths)
        checks=sweep.parity(model,encoded,cache,depths)
        del model
        gc.collect()
        mx.clear_cache()
        model,_=load(str(lab.MODEL),tokenizer_config={'trust_remote_code':False,'local_files_only':True})
        fit(model,tok,vocab,rows,dev,cache,checks,seed,arm)
    trace,control=[ev.read(p/'trace.json') for p in (dest,original)]
    meta=ev.read(dest/'run.json')
    paired=PATHS[f'corrected{seed}']
    if meta['adam']['bias_correction'] or meta['optimizer_source']!=ev.read(paired/'run.json')['optimizer_source']:
        raise ValueError('Unexpected optimizer')
    a,b=[mx.load(str(p/'adapters.safetensors')) for p in (dest,original)]
    if (trace['steps']!=control['steps'] or a.keys()!=b.keys()
            or not all(mx.array_equal(v,b[k]).item() for k,v in a.items())
            or ev.read(dest/'validation.json')!=ev.read(original/'validation.json')):
        raise ValueError('Could not reproduce the uncorrected prior control')
    result=dict(source=lab.sha(Path(__file__)),original=checkpoint(original),copy=checkpoint(dest),
                matched_tensors=len(a),matched_updates=len(trace['steps']),
                optimizer=meta['optimizer_source'],uncorrected_norms=trace['update_norms'],
                corrected_norms=ev.read(paired/'trace.json')['update_norms'])
    sft.dump(DATA/'reproduction.json',result)
    print('Matched all training losses, validation predictions and',len(a),'tensors',flush=True)


if __name__=='__main__':
    compare()
