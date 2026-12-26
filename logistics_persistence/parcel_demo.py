"""Explicit one-time preload for a dedicated local classroom database."""
from hashlib import sha256
from datetime import date
from pathlib import Path

from .errors import ConfigurationError

DEMO = Path(__file__).resolve().parents[1] / 'supabase' / 'demo'


def preload(conn, *, replay: date | None = None):
    files = [(DEMO / name).read_bytes() for name in ('olist.sql', 'parcels.sql')]
    if replay is not None:
        # Test harness only. Keep replay identity distinct from rolling demo data.
        files[1] = files[1].replace(b'current_date', f"(DATE '{replay.isoformat()}')".encode())
    digest = sha256(b'\n'.join(files)).hexdigest()
    if not conn.execute("""SELECT (inet_server_addr() IS NULL OR inet_server_addr() IN
        ('127.0.0.1'::inet,'::1'::inet)) AND business_key='parcel-demo' AS allowed
        FROM logistics.database_identity""").fetchone()['allowed']:
        raise ConfigurationError('Parcel demo needs its own local parcel-demo business.')
    saved = conn.execute("""SELECT payload FROM logistics.command_requests
        WHERE idempotency_key='parcel-demo-v1'""").fetchone()
    if saved and saved['payload'].get('sha256') == digest:
        return
    if conn.execute("""SELECT EXISTS(SELECT FROM logistics.command_requests)
        OR EXISTS(SELECT FROM logistics.core_bindings) OR EXISTS(SELECT FROM logistics.business_setup)
        OR EXISTS(SELECT FROM logistics.record_tables) AS occupied""").fetchone()['occupied']:
        raise ConfigurationError('Use a fresh database for this demo version.')
    conn.execute("""INSERT INTO logistics.command_requests(idempotency_key,operation,payload,result)
        VALUES ('parcel-demo-v1','demo.parcels',jsonb_build_object('sha256',%s::text),
                jsonb_build_object('through',coalesce(%s::date,(now() AT TIME ZONE 'America/Sao_Paulo')::date)-1))""", (digest,replay))
    for sql in files:
        conn.execute(sql.decode(), prepare=False)
