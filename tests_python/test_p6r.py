"""CPU checks for the recovery protocol and the audit boundary."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from p6r_common import REPORT, CANDIDATES, digest, ev
from p6r_data import build
from p6r_eval import verify_calls
from p6r_model import identify, stage, RUNS
from p6r_panel import cases
from p6r_review import verify
from p6r_score import decision


class PhaseSixRecovery(TestCase):
    def setUp(self):
        self.lock = dict(models=dict(supervised='s',preference='p'),coverage='original',
                         output_task='grammar')
        self.output = dict(stage='output',coverage=False,weights='p',structured=True,
                           source='adapted',ns=5000,digest='a',decision={'output':'x'},task_hash='grammar')
        self.inventory = dict(stage='coverage',coverage=True,weights='original',structured=True,
                              source='recorded',ns=0,digest='b',decision={'coverage':'y'})
        self.cache = {('b','original'):self.inventory['decision']}

    def test_immutable_review(self):
        rows = build()
        self.assertEqual(verify(rows)['no_legal_measure'],[])
        self.assertEqual(digest(rows),ev.read(REPORT/'training-lock.json')['rows'])
        rows[5]['rejected']=rows[5]['chosen']
        with self.assertRaises(ValueError):
            verify(rows)

    def test_registration(self):
        self.assertEqual(len(set(RUNS)),12)
        self.assertEqual(Counter(len(c['turns']) for c in cases()),{1:45,2:45,3:6})
        self.assertEqual(len(set(c['family'] for c in cases())),24)
        for suite,mode in RUNS:
            self.assertEqual(identify('coverage',mode,self.lock),'original')
            self.assertEqual(identify('reference_review',mode,self.lock),'stock')
            self.assertEqual(identify('stock',mode,self.lock),'stock')
            self.assertEqual(identify('output',mode,self.lock),self.lock['models'].get(mode,'stock'))
        self.assertEqual(stage({'properties':{'output':{}}}),'output')
        self.assertEqual(stage({'properties':{'output':{},'extra':{}}}),'stock')

    def test_replay_isolation(self):
        stats=verify_calls([self.output,self.inventory],'preference',self.lock,self.cache)
        self.assertEqual(stats['sources'],{'recorded':1,'adapted':1})
        for bad in [dict(self.inventory,decision={'coverage':'z'}),dict(self.inventory,weights='stock'),
                    dict(self.output,weights='s'),dict(self.output,ns=0),dict(self.output,task_hash='other'),
                    dict(self.output,source='recorded'),dict(self.output,stage='stock',weights='stock')]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                verify_calls([self.output,bad],'preference',self.lock,self.cache)

    def test_preference_must_beat_both(self):
        trial = dict(net=3,winning_families=2,losses=[],new_incorrect=[],new_control_failures=[])
        cases = {'fresh':dict(comparisons={k:deepcopy(trial) for k in
                              ['preference_vs_previous','supervised_vs_previous','preference_vs_supervised']})}
        browser = {k:dict(failed=[]) for k in ('previous',*CANDIDATES)}
        fit = dict(winners=dict(preference=dict(improved=2)))
        def passed():
            return decision(cases,browser,fit)['continue_research']
        self.assertTrue(passed())
        groups = cases['fresh']['comparisons']
        groups['preference_vs_supervised']['net']=2
        self.assertFalse(passed())
        groups['preference_vs_supervised']['net']=3
        groups['preference_vs_previous']['new_wrong_turns']=[['prompt',2]]
        self.assertFalse(passed())
        groups['preference_vs_previous']['new_wrong_turns']=[]
        fit['winners']['preference']['improved']=1
        self.assertFalse(passed())
