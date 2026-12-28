"""Optional broad offline transfer test. Never activate general-chat adapters in the app."""
import sys
from parcel16_model import DATA, ROOT, PATHS, PRIMARY, checkpoint, sft, ev, lab, verify
import parcel_sft_transfer as transfer

FOLDER = ROOT/'transfer'
PRIOR = DATA.parent/'parcel-sft'
OLD = transfer.OLD
prior = transfer.prior


def stock_answers():
    archived = transfer.archived()
    archived['flows'] = list(prior.flatten(ev.read(transfer.FOLDER/'stock-flows.json')).values())
    if archived != ev.read(PRIOR/'transfer.json')['responses']['stock']:
        raise ValueError('Different stock transfer answers')
    return archived


def generate():
    from mlx_lm.tuner.utils import load_adapters
    verify()
    path = PATHS[PRIMARY]
    if checkpoint(path)!=ev.read(DATA/'grid.json')[PRIMARY]['weights']:
        raise ValueError('Checkpoint changed')
    stock = stock_answers()
    FOLDER.mkdir(exist_ok=True)
    model,tok = sft.load(41)
    load_adapters(model,str(path))
    model.eval()
    if not (FOLDER/'primary-flows.json').exists():
        OLD.flows(model,tok,ev.lines(OLD.ROOT/'transfer.jsonl'),FOLDER,'primary')
    for split in prior.SPLITS:
        if (FOLDER/(split+'.json')).exists():
            continue
        answers = []
        for row in stock[split]:
            if row['id'].endswith('.1'):
                history = [lab.message('system',sft.SYSTEM)]
            history.append(lab.message('user',row['question']))
            reply = OLD.predict(model,tok,history)
            history.append(lab.message('assistant',reply['answer']))
            answers.append(dict(id=row['id'],question=row['question'],arm=row['arm'],**reply))
        sft.dump(FOLDER/(split+'.json'),answers)
        print('Finished',split,flush=True)


def packet():
    current = {s:ev.read(FOLDER/(s+'.json')) for s in prior.SPLITS}
    current['flows'] = list(prior.flatten(ev.read(FOLDER/'primary-flows.json')).values())
    return dict(stock=stock_answers(),primary=current)


def cards():
    data = packet()
    known = transfer.grades() | ev.read(PRIOR/'transfer-review.json')
    prompts = {}
    for c in ev.lines(OLD.ROOT/'transfer.jsonl'):
        for part,text in zip(prior.PARTS,[c['q'],*[u for u,_ in c['branches']],OLD.complete(c)],strict=True):
            prompts[c['id']+'.'+part] = text
    review = []
    for split in (*prior.SPLITS,'flows'):
        for question,items in prior.earlier.cards(data,split).items():
            for key,(answer,stop) in sorted(items.items()):
                if key not in known:
                    row = next(x for x in data['primary'][split] if x['id']==question)
                    review.append(dict(id=question,key=key,question=row.get('question',prompts.get(question)),
                                       answer=answer,stop=stop))
    sft.dump(FOLDER/'review-packet.json',review)
    print(len(review),'ungraded')


def score():
    data = packet()
    extra = ev.read(DATA/'transfer-review.json')
    if set(extra)!={r['key'] for r in ev.read(FOLDER/'review-packet.json')}:
        raise ValueError('Missing grades')
    previous = ev.read(PRIOR/'transfer-review.json')
    keys = {prior.tag(r) for obj in data.values() for group in obj.values() for r in group}
    reviewed = {k:v for k,v in previous.items() if k in keys}
    result = transfer.compare(data,reviewed | extra)
    sft.dump(DATA/'transfer.json',dict(checkpoint=checkpoint(PATHS[PRIMARY]),results=result,responses=data))
    print(result)


if __name__=='__main__':
    {'generate':generate,'cards':cards,'score':score}[sys.argv[1]]()
