"""Phase 5 context trial checks without weights or local services."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from unittest import TestCase

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import parcel5_context_data as material
from parcel5_context_eval import MODES, RUNS, verify_calls
from parcel5_context_holdout import holdout
from parcel5_context_model import NEW, OLD, adapted, stage
from parcel5_context_score import first_change
from parcel5_context_train import SEEDS, batches


class ContextTrial(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.refs=material.references()
        cls.coverage=material.old.node(material.old.MATERIALIZER,material.coverage_examples())
        cls.previous=material.ev.read(material.trial.DATA/'training.json')

    def test_no_answer_in_training_prompt(self):
        prompts=material.spans_input()
        self.assertEqual(len(prompts),160)
        for r in prompts:
            self.assertFalse({'id','target','selection','checks','expected'} & set(json.loads(r['user'])))
        relation=material.old.node(material.RELATIONS,self.refs)
        rows=material.old.node(material.RELATIONS,
            [r|dict(focus=p['schema']['properties']['focus']['enum'][0])
             for r,p in zip(self.refs,relation,strict=True)])
        for r in rows:
            self.assertEqual(list(json.loads(r['user'])),['previousRequest','question','focus'])
            self.assertEqual(stage(r['schema']),'reference_review')
        for row in self.coverage:
            self.assertEqual(stage(row['schema']),'coverage')
            self.assertEqual(row['schema'],self.previous[0]['schema'])
            self.assertEqual(row['prompt'],self.previous[0]['prompt'])

    def test_no_history_label_shortcut(self):
        grouped=defaultdict(list)
        for r in self.refs:
            grouped[r['previousRequest']].append(r['target']['relation'])
        self.assertEqual(len(grouped),56)
        self.assertTrue(all(len(v)==2 and v.count('continuation')==1 for v in grouped.values()))
        sizes=[(len(r['question'].split()),r['target']['relation']=='continuation') for r in self.refs]
        best=max(sum(((n<t)==side)==label for n,label in sizes)
                 for t in range(max(n for n,_ in sizes)+2) for side in (True,False))
        self.assertLessEqual(best/len(sizes),.60)

    def test_seeded_membership(self):
        rows=self.previous+self.coverage+self.refs
        targets={r['id']:r['target'] for r in rows}
        schedules=[]
        for seed in SEEDS:
            groups=batches(rows,seed)
            self.assertEqual(groups,batches(rows,seed))
            self.assertEqual(len(groups),56)
            self.assertCountEqual([k for g in groups for k in g],list(targets))
            for g in groups:
                self.assertEqual(len(g),8)
                self.assertEqual(Counter(targets[k].get('coverage') for k in g),
                                 {'available':4,'missing data':1,'unknown name':1,None:2})
                self.assertEqual(sum(targets[k].get('relation')=='continuation' for k in g),1)
            schedules.append(material.digest(groups))
        self.assertEqual(len(set(schedules)),len(SEEDS))

    def test_no_adaptation_of_write_or_other_routes(self):
        write={'properties':{'relation':{'enum':['independent','amendment','uncertain']}}}
        for schema in [write,{},dict(properties=dict(action={})),dict(properties=dict(intent={}))]:
            self.assertEqual(stage(schema),'stock')
            self.assertFalse(any(adapted(m,stage(schema)) for m in MODES))
        for mode in MODES:
            self.assertEqual(adapted(mode,'reference_review'),mode in NEW)
            self.assertEqual(adapted(mode,'coverage'),mode!='stock')

    def test_replay_cannot_replace_adapted_task(self):
        sample=self.coverage[0]
        tasks={'coverage':(sample['prompt'],sample['schema'])}
        call=dict(stage='coverage',coverage=True,prompt=sample['prompt'],schema=sample['schema'],
                  source='adapted',decision=sample['target'],digest='same')
        cache={'same':sample['target']}
        for mode in (*NEW,*OLD):
            verify_calls([call],mode,cache,tasks)
            for bad in (dict(source='recorded'),dict(source='stock'),dict(prompt='other')):
                with self.assertRaises(ValueError):
                    verify_calls([call|bad],mode,cache,tasks)
        with self.assertRaises(ValueError):
            verify_calls([call],'stock',cache,tasks)

    def test_independent_questions_and_all_seeds(self):
        cases,texts=holdout()
        lock=material.ev.read(material.REPORT/'holdout-lock.json')
        self.assertEqual(material.digest(cases),lock['keys'])
        self.assertEqual((len(cases),len(texts)),(96,159))
        self.assertEqual(lock['oracle'],'Checked 117 mismatched 0')
        self.assertEqual(Counter(len(c['turns']) for c in cases),{1:48,2:33,3:15})
        prompts=material.trial.BENCH['questions'](cases)
        self.assertTrue(all(set(r)<={'id','turns','control'} for r in prompts))
        self.assertEqual([m for suite,m in RUNS if suite=='fresh'],list(MODES))
        self.assertEqual([m for suite,m in RUNS if suite=='regression'],list(NEW))
        self.assertEqual(len(NEW),len(OLD))
        self.assertLess(material.overlap(texts,material.additions().values()),.8)

    def test_disputed_decision_attribution(self):
        first={'proposals':[{'action':'report'}]}
        def follow(label):
            return {'proposals':[{'focus':'that one'},{'relation':label},{'coverage':'available'}]}
        delta=first_change([first,follow('continuation')],[first,follow('independent')])
        self.assertEqual(delta['turn'],2)
        self.assertEqual(delta['fields'],['relation'])

    def test_restricted_inventory_and_separate_write_grammar(self):
        from copy import deepcopy
        sample=self.coverage[0]
        tasks={'coverage':(sample['prompt'],sample['schema'])}
        restricted=deepcopy(sample['schema'])
        for field in ('status','rank'):
            restricted['properties'][field]['enum']=restricted['properties'][field]['enum'][:1]
        call=dict(stage='coverage',coverage=True,prompt=sample['prompt'],schema=restricted,
                  source='adapted',decision=dict(coverage='available',status='all',rank='none'),digest='x')
        write={'properties':{'relation':{'enum':['independent','amendment','uncertain']}}}
        review=dict(stage='stock',coverage=False,schema=write,source='stock',
                    decision={'relation':'independent'},digest='y')
        for mode in NEW:
            verify_calls([call,review],mode,{},tasks)
            with self.assertRaises(ValueError):
                verify_calls([call|dict(decision=call['decision']|dict(rank='lowest'))],mode,{},tasks)
            with self.assertRaises(ValueError):
                verify_calls([call,review|dict(source='adapted')],mode,{},tasks)
