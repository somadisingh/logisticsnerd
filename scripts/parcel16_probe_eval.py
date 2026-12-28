"""Fresh live diagnostic, held apart from the predeclared application comparisons."""
from pathlib import Path
import subprocess
import sys

from parcel16_batch import CASES, HERE, BENCH, checked, ev, history, json, lab, overlap, sft, digest
from parcel16_batch_eval import ARMS, DATA, FOLDER, PATHS, grid, prior, verify_run

SOURCE = HERE/'parcel16-probes.py'
TESTS = ('stock',*ARMS)
CACHE = FOLDER/'probe-keys'
LOCK = DATA/'probe-lock.json'


def freeze():
    data = BENCH['generated'](SOURCE.name)
    previous = history()+[json.loads(r['user'])['question'] for r in checked()]
    previous.extend(q for c in BENCH['generated'](CASES.name) for q in c['turns'])
    questions = {f"{c['id']}.{i}":q for c in data for i,q in enumerate(c['turns'])}
    max_overlap = overlap(questions,previous)
    if len(data)!=32 or len(set(questions.values()))!=38:
        raise ValueError('Incorrect probe size or duplicate question')
    CACHE.mkdir()
    sft.dump(CACHE/'unseen-keys.json',data)
    oracle = subprocess.check_output([sys.executable,str(HERE/'check-parcel-phase31-keys.py'),
                                      str(CACHE),'--expected-total','26'],text=True)
    sft.dump(FOLDER/'probe.json',BENCH['questions'](data))
    record = dict(source=lab.sha(SOURCE),driver=lab.sha(Path(__file__)),cases=digest(data),
                  prompts=lab.sha(FOLDER/'probe.json'),arms=TESTS,max_overlap=max_overlap,
                  prior_turns=len(previous),oracle=oracle.strip(),batch=lab.sha(DATA/'batch-lock.json'))
    sft.dump(LOCK,record)
    print(record)


def check():
    record = ev.read(LOCK)
    data = ev.read(CACHE/'unseen-keys.json')
    if (record['source']!=lab.sha(SOURCE) or record['driver']!=lab.sha(Path(__file__))
            or record['cases']!=digest(data) or record['prompts']!=lab.sha(FOLDER/'probe.json')
            or record['batch']!=lab.sha(DATA/'batch-lock.json') or list(TESTS)!=record['arms']):
        raise ValueError('Probe changed')
    return data


def run():
    PATHS.update(ARMS)
    if grid()!=ev.read(DATA/'batch-grid.json'):
        raise ValueError('Weights changed')
    for mode in TESTS:
        check()
        dest = FOLDER/('probe-'+mode)
        if (dest/'verified.json').exists():
            if ev.read(dest/'verified.json')!=verify_run('probe',mode):
                raise ValueError('Edited run')
            continue
        prior.run_application('probe',mode,FOLDER,'scripts/parcel16_batch_eval.py')
        sft.dump(dest/'verified.json',verify_run('probe',mode))


if __name__=='__main__':
    {'freeze':freeze,'run':run}[sys.argv[1]]()
