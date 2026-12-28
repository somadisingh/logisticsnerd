"""Validate independently calculated reference values without reading user questions."""
import atexit
from dataclasses import replace
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

import fasteners
import pgserver
from pgserver.postgres_server import PostgresServer

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from logistics_persistence.db import connect
from logistics_persistence.migrate import initialize_database
from logistics_persistence.parcel_demo import preload
from logistics_persistence.semantics.catalog import Access, AGGREGATES, QUANTITIES
from logistics_persistence.semantics.execute import catalog, execute

key_plan = runpy.run_path(str(HERE / 'check-parcel-phase31-keys.py'))['key_plan']


def plan_for(key, names):
    # The earlier checker only decodes grouped aggregates with single-word targets.
    # Read aggregate headings from scoring metadata via the frozen catalog.
    scope = key['scope']
    title, _, group = scope[0].strip('*').partition(' by ')
    rank = ''
    for prefix, order in (('Highest ', 'desc'), ('Lowest ', 'asc')):
        if title.startswith(prefix):
            title, rank = title[len(prefix):].capitalize(), order
    for metric, label in AGGREGATES.items():
        for target, (_, _, _, noun) in QUANTITIES.items():
            if title == f'{label} {noun}':
                base = key_plan(dict(key, scope=scope[1:]), names)
                return replace(base, metric=metric, target=target, group=group, order=rank)
    return key_plan(key, names)


def verify_keys(cases, benchmark):
    access = Access()
    answers = {}
    bad = []
    with TemporaryDirectory(prefix='daily-keys-', dir='/tmp') as tmp:
        PostgresServer._lock = fasteners.InterProcessLock(str(Path(tmp) / 'pg.lock'))
        db = pgserver.get_server(Path(tmp) / 'data', cleanup_mode='stop')
        try:
            url = db.get_uri()
            initialize_database(url, 'parcel-demo', parcel_demo=False)
            with connect(url, 'parcel-demo') as conn, conn.transaction():
                preload(conn, replay=benchmark['ANCHOR'])
                conn.execute("SET LOCAL TIME ZONE 'America/Sao_Paulo'")
                names = {v: k for k, values in catalog(conn, access).items() for v in values}
                total = conn.execute('SELECT count(*) AS n FROM demo_deliveries').fetchone()['n']
                for case in cases:
                    for i, step in enumerate(case['checks'], 1):
                        if step['expected'] is None:
                            continue
                        name = f"{case['id']}/{i}"
                        plan = plan_for(step, names)
                        text = execute(conn, plan, access)
                        mock = dict(status=200, checked=True, label='Parcel demo', decision='model', answer=text)
                        if benchmark['trajectory']({'checks': [step]}, [mock]) != 'passed':
                            bad.append((name, step, text))
                        answers[name] = text
        finally:
            db._cleanup()
            atexit.unregister(db._cleanup)
    if bad:
        raise ValueError(bad)
    return dict(deliveries=total, date=benchmark['ANCHOR'].isoformat(), checked=len(answers), answers=answers)
