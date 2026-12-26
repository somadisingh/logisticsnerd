from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from tempfile import TemporaryDirectory

from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.errors import RaiseException

from logistics_persistence.db import connect
from logistics_persistence.errors import ConfigurationError
from logistics_persistence.migrate import initialize_database
from logistics_persistence.parcel_demo import DEMO
from .common import PostgresCase


class ParcelDemoTests(PostgresCase):
    @classmethod
    def new_database(cls):
        name = 'logistics_test_parcel_' + uuid4().hex

        def remove():
            with connect(cls.dsn) as conn:
                conn.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(name)))

        with connect(cls.dsn) as conn:
            conn.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
        cls.addClassCleanup(remove)
        return make_conninfo(cls.dsn, dbname=name)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.demo = cls.new_database()
        initialize_database(cls.demo, 'parcel-demo', parcel_demo=True)

    def test_isolation_and_replay(self):
        with self.assertRaises(ConfigurationError):
            initialize_database(self.dsn, 'test-business', parcel_demo=True)
        self.assertIsNone(self.conn.execute("SELECT to_regclass('logistics.demo_parcels') AS t").fetchone()['t'])
        self.assertEqual(initialize_database(self.demo, 'parcel-demo', parcel_demo=True), [])
        with connect(self.demo) as conn:
            self.assertEqual(conn.execute('SELECT count(*) AS n FROM demo_deliveries').fetchone()['n'], 6718)

    def test_occupied_demo_is_rejected(self):
        dsn = self.new_database()
        initialize_database(dsn, 'parcel-demo')
        with connect(dsn) as conn:
            conn.execute("INSERT INTO core_bindings(kind,external_key) VALUES('customer','existing')")
        with self.assertRaises(ConfigurationError):
            initialize_database(dsn, 'parcel-demo', parcel_demo=True)

    def test_changed_data_rolls_back(self):
        dsn = self.new_database()
        with TemporaryDirectory() as folder, patch('logistics_persistence.parcel_demo.DEMO', Path(folder)):
            for name in ('olist.sql','parcels.sql'):
                (Path(folder)/name).write_bytes((DEMO/name).read_bytes())
            with (Path(folder)/'olist.sql').open('a') as sql:
                sql.write('DELETE FROM parcel_source WHERE city=2;')
            with self.assertRaisesRegex(RaiseException, 'integrity checks'):
                initialize_database(dsn, 'parcel-demo', parcel_demo=True)
        with connect(dsn) as conn:
            self.assertIsNone(conn.execute("SELECT to_regclass('logistics.demo_parcels') AS t").fetchone()['t'])
