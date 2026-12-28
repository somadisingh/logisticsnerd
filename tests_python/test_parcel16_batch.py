"""Phase 5 experiment invariants independent of the GPU and the research cache."""
from collections import Counter
import json
from pathlib import Path
import sys
from unittest import TestCase

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from parcel16_batch import batches, checked, digest, supplement
from parcel16_batch_eval import DATA, SEEDS, ev
from parcel16_batch_score import first_changes
from parcel16_data import BENCH, materialize
from parcel16_model import merge, replay


class BatchComparison(TestCase):
    def test_materialize_through_frozen_application(self):
        original = materialize()
        self.assertEqual(original,ev.read(DATA/'training.json'))
        rows = checked()
        self.assertEqual(original+supplement(),rows)
        self.assertEqual(len(set(r['user'] for r in rows)),288)
        for r in rows:
            data=json.loads(r['user'])
            self.assertEqual(set(data),{'question','highlighted','entities','same_bound'})
            self.assertIn(data['highlighted'],data['question'])
            self.assertEqual(r['split'],'train')
        for r in rows[len(original):]:
            self.assertEqual(json.loads(r['user'])['entities'],{})

    def test_training_order_and_contrast_pairs(self):
        rows=checked()
        by_key={r['id']:r for r in rows}
        orders=ev.read(DATA/'batch-lock.json')['orders']
        self.assertEqual(len(set(orders.values())),len(SEEDS))
        for seed in SEEDS:
            groups=batches(rows,seed)
            self.assertEqual(len(groups),48)
            self.assertEqual(digest(groups),orders[str(seed)])
            self.assertEqual(sorted(k for g in groups for k in g),sorted(by_key))
            for group in groups:
                self.assertEqual(Counter(by_key[k]['target']['coverage'] for k in group),
                                 {'available':4,'missing data':1,'unknown name':1})
                a,b=[json.loads(by_key[k]['user']) for k in group[:2]]
                full,part=a.pop('entities'),b.pop('entities')
                self.assertEqual(a,b)
                self.assertTrue(part.items()<full.items())
                self.assertEqual(len(full)-len(part),1)
        with self.assertRaises(ValueError):
            batches(rows[:-1],SEEDS[0])

    def test_replay_is_limited_to_matching_stock_output(self):
        valid=dict(source='stock',coverage=False,digest='same',decision={'action':'report'})
        calls=[valid,dict(valid,coverage=True,digest='unusable'),
               dict(valid,source='adapted',digest='unusable')]
        self.assertEqual(merge({},calls),{'same':valid['decision']})
        with self.assertRaises(ValueError):
            merge({},[valid,dict(valid,decision={'action':'other'})])
        with self.assertRaises(ValueError):
            merge({},[dict(valid,decision={'coverage':'available'})])
        for mode in ('stock',*[f'b{i}_{i}' for i in SEEDS]):
            self.assertFalse(replay('probe',mode))

    def test_unseen_probes_have_no_answers_in_prompts(self):
        cases=BENCH['generated']('parcel16-probes.py')
        self.assertEqual(digest(cases),ev.read(DATA/'probe-lock.json')['cases'])
        prompts=BENCH['questions'](cases)
        self.assertEqual(len(prompts),32)
        self.assertEqual(len({q for r in prompts for q in r['turns']}),38)
        self.assertTrue(all(set(p)<={'id','turns','control'} for p in prompts))
        self.assertEqual(sum(s['expected'] is not None for c in cases for s in c.get('checks',[])),26)

    def test_first_divergence_counts_each_scenario_once(self):
        ok={'proposals':[{'coverage':'available','status':'all'}]}
        rejected={'proposals':[{'coverage':'missing data','status':'all'}]}
        data=first_changes({'a':[ok,ok,ok]},{'a':[ok,rejected,rejected]},['a'])
        self.assertEqual(data['changes']['a']['turn'],2)
        self.assertEqual(data['summary'],{'available to missing data':1})
