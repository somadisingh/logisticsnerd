"""Phase 5 offline invariants. No access to MLX, the app server, or training outputs needed."""
from collections import Counter
import json
from pathlib import Path
import sys
from unittest import TestCase

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from parcel_dialogue_data import (BENCH, DATA, MATERIALIZER, NEW_CASES, base, digest, ev, node,
                                   prompts, requests, substitute, summarize)
from parcel_dialogue_eval import MODES, PRIMARY, RUNS, SEEDS
from parcel_dialogue_model import responses
from parcel_dialogue_score import contrast


class DialogueDesign(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=ev.read(base.DATA/'batch-training.json')
        cls.items=requests()
        cls.rows=node(MATERIALIZER,cls.items)

    def test_real_prior_bound_and_coverage_call(self):
        counts=summarize(self.rows)
        self.assertEqual(counts['coverage'],{'available':96,'missing data':24,'unknown name':24})
        self.assertGreater(counts['nonempty_bounds'],0)
        self.assertGreater(counts['short'],0)
        self.assertEqual(len({r['user'] for r in self.rows}),len(self.rows))
        for source,row,inspect in zip(self.items,self.rows,prompts(self.items),strict=True):
            state=json.loads(inspect['user'])
            self.assertEqual(state['previous'],json.loads(json.dumps(source['offer']['input']['previous'])))
            self.assertIsNotNone(state['previous'])
            self.assertNotIn('target',state)
            self.assertNotIn('selection',state)
            user=json.loads(row['user'])
            self.assertEqual(set(user),{'entities','same_bound','highlighted','question'})
            self.assertEqual(user['same_bound'],state['same_bound'])
            self.assertIn(user['highlighted'],user['question'])
            self.assertEqual(row['target'],source['target'])

    def test_slots_keep_orders_and_class_balance(self):
        changed,mapping=substitute(self.old,self.rows)
        self.assertEqual(len(mapping),144)
        self.assertEqual(len(set(mapping.values())),144)
        self.assertEqual(sum(x==y for x,y in zip(self.old,changed)),144)
        self.assertEqual(summarize(self.old)['coverage'],summarize(changed)['coverage'])
        for left,right in zip(self.old,changed,strict=True):
            self.assertEqual(left['id'],right['id'])
            self.assertEqual(left['target']['coverage'],right['target']['coverage'])
            if left['id'].endswith('-full'):
                self.assertEqual(left['id'] in mapping,left['id'].replace('-full','-partial') in mapping)
        for seed in SEEDS:
            prior=base.batches(self.old,seed)
            self.assertEqual(prior,base.batches(changed,seed))
            self.assertEqual(digest(prior),ev.read(base.DATA/'batch-lock.json')['orders'][str(seed)])
        with self.assertRaises(ValueError):
            substitute(self.old,self.rows[:-1])

    def test_complete_frozen_design(self):
        cases=BENCH['generated'](NEW_CASES.name)
        lock=ev.read(DATA/'evaluation-lock.json')
        self.assertEqual(digest(cases),lock['keys']['fresh'])
        self.assertEqual(Counter(len(c['turns']) for c in cases),{1:24,2:24,3:8})
        self.assertEqual(len({q for c in cases for q in c['turns']}),96)
        self.assertEqual(Counter(c['family'] for c in cases),lock['families'])
        self.assertEqual(sum(s['expected'] is not None for c in cases for s in c.get('checks',[])),70)
        self.assertTrue(all(set(r)<={'id','turns','control'} for r in BENCH['questions'](cases)))
        self.assertEqual(len(set(MODES)),13)
        self.assertEqual(len([m for s,m in RUNS if s=='fresh']),13)
        self.assertEqual([m for s,m in RUNS if s=='regression'],[PRIMARY])
        self.assertEqual(responses('fresh','stock'),{})
        self.assertEqual(responses('browser',PRIMARY),{})

    def test_factor_contrasts_and_interaction(self):
        values={}
        for seed in SEEDS:
            for arm,effect in dict(base=0,corrected=3,dialogue=2,both=6).items():
                values[f'{arm}{seed}']=effect+seed
        summary=contrast(values)
        self.assertEqual(summary['average']['optimizer'],3.5)
        self.assertEqual(summary['average']['data'],2.5)
        self.assertEqual(summary['average']['interaction'],1)
        self.assertEqual(summary['seeds']['41']['data_corrected'],3)
        self.assertEqual(contrast(dict.fromkeys(values,5))['average']['interaction'],0)
