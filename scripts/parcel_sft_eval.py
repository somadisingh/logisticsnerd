"""Frozen parcel comparison. Model code, test questions and score keys stay separate."""
import argparse
import atexit
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from guide_services import workspace, stop
from parcel_sft import CACHE, DATA, lab, ev, sft, verify
from parcel_sft_model import checkpoint

HERE = Path(__file__).resolve().parent
BENCH = runpy.run_path(str(HERE / 'benchmark-parcel-phase33.py'))
ARCHIVE = lab.ROOT / 'docs/parcel-pre5-results.json'
FRESH = HERE / 'parcel-sft-cases.py'
FOLDER = CACHE / 'evaluation'


def suites():
    archive = ev.read(ARCHIVE)
    history = BENCH['baseline']()[0]
    targeted = BENCH['application_baseline']()[0]
    fresh = BENCH['generated'](FRESH.name)
    return dict(regression=history, application=targeted, fresh=fresh), dict(
        regression=archive['regression']['outcomes'],
        application={k:v['current']['outcome'] for k, v in
                     (archive['live_professor'] | archive['live_new']).items()})


def digest(data):
    return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def split_check(batches):
    from parcel_sft_grid import examples
    past = [q for name in ('regression', 'application') for c in batches[name] for q in c['turns']]
    for base in (sft.pool.seed.ROOT, sft.pool.ROOT):
        past.extend(q for path in base.glob('*.jsonl') for r in ev.lines(path) for q, _ in r['turns'])
    prior = [(ev.words(q),q) for q in set(past)]
    for split in ('train','dev','fresh'):
        if split == 'fresh':
            questions = {q for r in batches[split] for q in r['turns']}
        else:
            questions = {json.loads(r['user'])['question'] for r in examples() if r['split']==split}
        for q in questions:
            words = ev.words(q)
            for other, old in prior:
                if len(words & other) >= .8 * len(words | other):
                    raise ValueError(f'{split} overlap: {q} / {old}')
        prior.extend((ev.words(q),q) for q in questions)


def freeze():
    baseline = verify()
    batches, references = suites()
    split_check(batches)
    if len(references['regression']) != 670 or Counter(references['regression'].values())['passed'] != 499:
        raise ValueError('Expected corrected Phase 3.3 outcomes')
    if ev.read(CACHE / 'unseen-keys.json') != batches['fresh']:
        raise ValueError('Recheck the numerical keys')
    files = [FRESH, DATA / 'inventory.json', DATA / 'protocol.md',
             HERE / 'parcel_sft_model.py', HERE / 'parcel_sft_grid.py', HERE / 'parcel-sft-examples.mjs']
    FOLDER.mkdir(parents=True, exist_ok=True)
    for name, batch in batches.items():
        sft.dump(FOLDER / (name+'.json'), BENCH['questions'](batch))
    lock = dict(baseline=baseline, adapter=checkpoint(), reference=lab.sha(ARCHIVE),
                sources={str(p.relative_to(lab.ROOT)):lab.sha(p) for p in files},
                keys={name:digest(batch) for name,batch in batches.items()},
                prompts={name:lab.sha(FOLDER / (name+'.json')) for name in batches})
    sft.dump(DATA / 'freeze.json', lock)
    print(lock)


def check_lock():
    locked = ev.read(DATA / 'freeze.json')
    if verify() != locked['baseline'] or checkpoint() != locked['adapter']:
        raise ValueError('Model or baseline changed')
    for name, fingerprint in locked['sources'].items():
        if lab.sha(lab.ROOT / name) != fingerprint:
            raise ValueError('Changed experiment file ' + name)
    for name, fingerprint in locked['prompts'].items():
        if lab.sha(FOLDER / (name+'.json')) != fingerprint:
            raise ValueError('Changed question set ' + name)
    return locked


def evaluate(suite, mode):
    check_lock()
    run_application(suite, mode, FOLDER, 'scripts/parcel_sft_model.py')
    dest = FOLDER / (suite + '-' + mode)
    browser_score(dest) if suite == 'browser' else read_run(dest)


def run_application(suite, mode, root, selector):
    """Independent temporary database, unchanged middleware and evaluator."""
    import fasteners
    import pgserver
    from pgserver.postgres_server import PostgresServer
    sys.path.insert(0, str(lab.ROOT))
    from logistics_persistence import core
    from logistics_persistence.db import connect
    from logistics_persistence.migrate import initialize_database
    from logistics_persistence.parcel_demo import preload

    dest = root / (suite + '-' + mode)
    dest.mkdir()
    model_port = 11439
    business = 'parcel-demo'
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp, ExitStack() as stack:
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            probe.bind(('127.0.0.1',model_port))
        log = stack.enter_context((dest / 'model.log').open('x'))
        model = subprocess.Popen(['bash','scripts/parcel-sft.sh',selector,
                                  str(dest),mode,str(model_port)], stdout=log, stderr=subprocess.STDOUT,
                                 env={k:v for k,v in os.environ.items() if k in ('PATH','HOME','TMPDIR')})
        stack.callback(stop, model)
        PostgresServer._lock = fasteners.InterProcessLock(str(Path(tmp) / 'pg.lock'))
        db = pgserver.get_server(Path(tmp) / 'data', cleanup_mode='stop')
        stack.callback(atexit.unregister, db._cleanup)
        stack.callback(db._cleanup)
        url = db.get_uri()
        initialize_database(url, business, parcel_demo=suite=='browser')
        if suite != 'browser':
            with connect(url, business) as conn, conn.transaction():
                preload(conn, replay=BENCH['ANCHOR'])
        with connect(url, business) as conn:
            core.bind_reference(conn,'actor','tester',{'name':'Tester','can_approve_purchases':True},'test-approver')
        env = dict(os.environ, LOGISTICS_DATABASE_URL=url, LOGISTICS_API_TOKEN=secrets.token_hex(32),
                   LOGISTICS_ACTOR_REF='tester', LOGISTICS_BUSINESS_KEY=business,
                   LOGISTICS_GUIDE_BACKEND='mlx', LOGISTICS_GUIDE_OLLAMA_PORT=str(model_port),
                   LOGISTICS_GUIDE_BUILTIN='true', SEMANTIC_CASES=str(root / (suite+'.json')))
        for k in ('SEMANTIC_PASSES','SEMANTIC_FILTER','SEMANTIC_MODES'):
            env.pop(k,None)
        for _ in range(900):
            if model.poll() is not None:
                raise RuntimeError('Model did not start, see '+str(log.name))
            try:
                with urlopen(f'http://127.0.0.1:{model_port}/api/tags',timeout=1):
                    break
            except OSError:
                time.sleep(.1)
        else:
            raise TimeoutError('Model startup timed out')
        stack.enter_context(workspace(env,5187))
        script = 'test-parcel-chat' if suite == 'browser' else 'evaluate-semantics'
        print(suite,mode,'started',flush=True)
        with (dest/'run.log').open('x') as output:
            process = subprocess.run(['node',f'scripts/{script}.mjs'], env=env,
                                     stdout=output,stderr=subprocess.STDOUT)
        if suite != 'browser':
            process.check_returncode()
        print(suite, mode, 'finished',flush=True)


def browser_score(folder):
    rows = [json.loads(s) for s in (folder/'run.log').read_text().splitlines() if s.startswith('{"checked"')]
    if len(rows)!=1 or rows[0]['checked'] != 24 or rows[0]['passed']+len(rows[0]['failed'])!=24:
        raise ValueError('Incomplete browser run')
    return rows[0]


def read_run(folder, *, replay_modes=('replay','seed73','seed109')):
    data = BENCH['CHECK']['load'](folder/'run.log')
    if set(data) != {('phase33',1)}:
        raise ValueError('Invalid run')
    rows = data['phase33',1]
    suite, mode = folder.name.split('-')
    prompts = ev.read(folder.parent / (suite + '.json'))
    if list(rows) != [r['id'] for r in prompts]:
        raise ValueError('Incomplete scenario list')
    for r in prompts:
        replies = rows[r['id']]
        if len(replies)!=len(r['turns']) or any('could not verify this request' in step['answer'] for step in replies):
            raise ValueError('Incomplete inference ' + r['id'])
    calls = ev.lines(folder/'calls.jsonl')
    if not any(r['coverage'] for r in calls) or any(
            (r['source']=='adapted') != (r['coverage'] and mode!='stock')
            or (r['source']=='recorded' and mode not in replay_modes) for r in calls):
        raise ValueError('Unexpected model provenance')
    return rows, Counter(r['source'] for r in calls)


if __name__ == '__main__':
    os.chdir(lab.ROOT)
    parser = argparse.ArgumentParser()
    parser.add_argument('runs',nargs='+')
    for item in parser.parse_args().runs:
        if item == 'freeze':
            freeze()
        else:
            suite, mode = item.split('-')
            if suite not in ('browser','fresh','application','regression') or mode not in (
                    'stock','primary','replay','seed73','seed109'):
                parser.error('Unknown comparison')
            evaluate(suite,mode)
