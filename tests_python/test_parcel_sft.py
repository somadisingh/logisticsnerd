"""Research harness invariants. Do not need MLX, PostgreSQL, or cached decisions."""
import json
from pathlib import Path
import sys
from unittest import TestCase
import tempfile

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / 'scripts'))
from parcel_sft import DATA, ev, lab, verify
from parcel_sft_eval import BENCH, digest
from parcel_sft_grid import examples
from parcel_sft_model import shared_stock
from parcel_sft_score import paired, properties, families


class PhaseFive(TestCase):
    def test_corrected_baseline_and_checkpoints_are_pinned(self):
        lock = ev.read(DATA/'freeze.json')
        self.assertEqual(verify(),lock['baseline'])
        archive = ev.read(HERE/'docs/parcel-pre5-results.json')
        self.assertEqual(len(archive['regression']['outcomes']),670)
        self.assertEqual(archive['regression']['current']['passed'],499)
        self.assertEqual(sum(r['current']['outcome']=='passed' for r in archive['live_new'].values()),8)
        for name, fingerprint in lock['sources'].items():
            self.assertEqual(lab.sha(HERE/name),fingerprint)

    def test_matching_request_does_not_reuse_stock_inventory(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)/'fresh-stock'
            directory.mkdir()
            rows = [dict(source='stock',digest=k,coverage=c,decision={'status':'all'})
                    for k,c in [('a',True),('b',False)]]
            log = directory/'calls.jsonl'
            log.write_text(''.join(json.dumps(r)+'\n' for r in rows))
            cache = shared_stock(directory.parent)
            self.assertEqual(set(cache),{'b'})
            self.assertEqual(len(cache['b']),1)
            log.write_text(json.dumps(dict(rows[0],source='adapted')))
            with self.assertRaises(ValueError):
                shared_stock(directory.parent)

    def test_decision_examples_use_disjoint_families_and_no_label_in_input(self):
        rows = examples()
        split = {s:{r['id'].rsplit('-',1)[0] for r in rows if r['split']==s} for s in ('train','dev')}
        self.assertFalse(split['train'] & split['dev'])
        self.assertEqual(len(rows),60)
        for row in rows:
            payload = json.loads(row['user'])
            self.assertEqual(set(payload),{'question','highlighted','entities','same_bound'})
            self.assertIn(payload['highlighted'],payload['question'])
            self.assertEqual(set(row['target']),set(row['schema']['properties']))

    def test_fresh_questions_and_branch_counts(self):
        cases = BENCH['generated']('parcel-sft-cases.py')
        self.assertEqual(digest(cases),ev.read(DATA/'freeze.json')['keys']['fresh'])
        prompts = BENCH['questions'](cases)
        self.assertEqual(len({p['id'] for p in prompts}),64)
        self.assertTrue(all(set(p)<={'id','turns','control'} for p in prompts))
        replies = {}
        for c in cases:
            replies[c['id']] = [dict(answer=f"**Deliveries**\n{s['expected']}", checked=True,
                                     label='Parcel demo',status=200) for s in c.get('checks',[])]
        self.assertEqual(set(properties(cases,replies).values()),{True})
        # A withheld value cannot turn a missing measurement into a passing identity.
        replies[cases[0]['id']][0]['checked'] = False
        self.assertIsNone(properties(cases,replies)['partition'])
        report = dict(outcomes={c['id']:'passed' for c in cases},
                      steps={c['id']:['passed']*len(c['turns']) for c in cases})
        paired_cases = families(cases,report)['branches']
        self.assertEqual(len(paired_cases),6)
        self.assertTrue(all(g['complete'] for g in paired_cases.values()))
        family = next(iter(paired_cases))
        key = next(c['id'] for c in cases if c['family']==family)
        report['steps'][key][1] = 'incorrect'
        self.assertFalse(families(cases,report)['branches'][family]['complete'])

    def test_net_gain_cannot_mask_loss_or_new_wrong_result(self):
        reference = dict(x='passed', y='incorrect', z='withheld', w='withheld')
        current = dict(x='withheld',y='passed',z='incorrect',w='passed')
        r = paired(reference,current)
        self.assertEqual(r['losses'], ['x'])
        self.assertEqual(r['gains'], ['w','y'])
        self.assertEqual(r['new_incorrect'], ['z'])
        with self.assertRaises(ValueError):
            paired(reference,dict(current,other='passed'))
