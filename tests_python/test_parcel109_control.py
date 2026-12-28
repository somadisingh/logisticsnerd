"""Check control selection and the packaged checkpoint without GPU inference."""
from collections import Counter
import json
from pathlib import Path
import sys
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from parcel109_mlx import uses_coverage
from parcel5_baseline import MANIFEST, sha


class ParcelControl(TestCase):
    def test_coverage_only(self):
        self.assertTrue(uses_coverage({'properties': {'coverage': {}, 'status': {}, 'rank': {}}}))
        for field in ('relation', 'action', 'measure', 'verdict', 'focus'):
            self.assertFalse(uses_coverage({'properties': {field: {'description': 'coverage'}}}))
        for schema in (None, {}, {'properties': None}):
            self.assertFalse(uses_coverage(schema))

    def test_control_matches_evaluated_weights(self):
        spec = json.loads((ROOT / MANIFEST).read_text())
        folder = ROOT / 'models/parcel-109'
        for name, digest in spec['files'].items():
            self.assertEqual(sha(folder / name), digest)
        for ref in spec['benchmarks'].values():
            run = json.loads((ROOT / ref['source']).read_text())['runs'][ref['run']]
            weights = run['receipt']['weights'] if 'receipt' in run else {'coverage': run['run']['weights']}
            self.assertEqual(weights, {'coverage': spec['files']['adapters.safetensors']})
            self.assertEqual(Counter(run['outcomes'].values()), ref['counts'])
