"""Offline package, isolation and fail-closed checks without a training cache."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import parcel_pre7_frozen as frozen


class FrozenPre7(TestCase):
    coverage = ROOT / 'models/parcel-109'

    def test_verified_package(self):
        lock, paths = frozen.verify_heads(self.coverage)
        self.assertEqual(set(paths), {'relation', 'output'})
        self.assertEqual(lock['admitted'], ['relation'])
        self.assertEqual(frozen.LOCK_SHA, json.loads(
            (ROOT / 'docs/parcel-pre7/results.json').read_text())['lock'])

    def test_swapped_head_rejected(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            for name in frozen.HEADS:
                (path / f'{name}.npz').write_bytes((frozen.PACKAGE / 'output.npz').read_bytes())
            with self.assertRaisesRegex(ValueError, 'relation'):
                frozen.verify_heads(self.coverage, path)

    def test_only_registered_tasks(self):
        lock, _ = frozen.verify_heads(self.coverage)

        def request(field, prompt='example'):
            schema = {'properties': {field: {'enum': ['continuation', 'independent', 'ambiguous']}}}
            return {'messages': [{'content': prompt}], 'format': schema}

        self.assertEqual(frozen.route(request('coverage'), lock), 'coverage')
        for field in ('relation', 'measure', 'verdict', 'duration', 'focus'):
            self.assertEqual(frozen.route(request(field), lock), 'stock')
        with self.assertRaises(ValueError):
            frozen.route(request('output'), lock)
        lock['prompts']['relation'] = frozen.digest('review')
        self.assertEqual(frozen.route(request('relation', 'review'), lock), 'relation')
        with self.assertRaises(ValueError):
            frozen.route(request('measure', 'review'), lock)
        body = request('output')
        lock['output_task'] = frozen.digest(['example', body['format']])
        self.assertEqual(frozen.route(body, lock), 'output')
