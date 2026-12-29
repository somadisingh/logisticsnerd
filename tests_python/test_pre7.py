"""Pre7 targeted CPU checks. No benchmark labels are used to generate replies."""
from copy import deepcopy
from pathlib import Path
import sys
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import pre7_common as pc
import pre7_eval as pe
from pre7_features import decisions, sample, safeguards, safe
from pre7_model import identify
from pre7_score import controls,decision,contrasts


class Pre7(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = pc.ev.read(pc.REPORT/'training-lock.json')
        cls.rows = {task:pc.ev.read(pc.WORK/f'{task}.json') for task in pc.TASKS}
        cls.signatures = cls.lock['data']['prompts']

    def test_records(self):
        pc.check_sources(self.lock)
        rows = sum(self.rows.values(),[])
        self.assertEqual(pc.validate(rows,pc.prior_questions()),self.lock['data'])
        for task,group in self.rows.items():
            self.assertEqual(len(sample(group)),24)
            for i in sample(group):
                self.assertEqual(group[i]['split'],'dev')
                self.assertEqual(identify(pc.digest(group[i]['prompt']),group[i]['schema'],self.signatures),task)

    def test_grammar_paths(self):
        r = next(r for r in self.rows['plan'] if r['target']['measure']=='median_volume')
        tokens,steps = decisions(r,lambda text:list(text.encode()))
        self.assertTrue(any(key=='measure' for _,key,_,_ in steps))
        for pos,_,y,choices in steps:
            self.assertEqual(tokens[pos],y)
            self.assertGreater(len(choices),1)
            self.assertIn(y,choices)
        for row in self.rows['verify'][:4]:
            _,steps = decisions(row,lambda text:list(text.encode()))
            self.assertEqual({key for _,key,_,_ in steps},{'verdict'})

    def test_write_protection_and_disputed_context(self):
        schema = dict(properties=dict(relation=dict(enum=['independent','amendment','uncertain'])))
        self.assertEqual(identify('other',schema,self.signatures),'stock')
        with self.assertRaises(ValueError):
            identify(self.signatures['relation'],schema,self.signatures)
        self.assertFalse(pe.exposed([dict(proposals=[{'relation':'independent'}])]))
        self.assertEqual(pe.exposed([dict(proposals=[{'focus':'desk'},{'relation':'independent'}])]),{'relation'})

    def test_guard_direction(self):
        targets = [dict(missing='none',verdict='correct') for _ in range(20)]
        predictions = deepcopy(targets)
        predictions[0]['verdict']='period'
        old = safeguards('verify',targets,targets)
        new = safeguards('verify',targets,predictions)
        self.assertTrue(safe('verify',old,new))
        self.assertFalse(safe('verify',old,new,live=True))
        self.assertFalse(safe('relation',old,new))
        self.assertTrue(safe('plan',old,new))
        self.assertFalse(safe('plan',old,dict(n=20,errors=2)))
        rows = self.rows['verify']
        sampled = [rows[i]['target'] for i in sample(rows)]
        self.assertEqual(safeguards('verify',sampled,sampled),dict(n=12,errors=0))
        self.assertFalse(decision({})['improved_and_corroborated'])

    def test_replay_denial(self):
        lock = dict(admitted=['duration'],weights={'duration':'learned'},prompts=self.signatures)
        call = dict(stage='duration',schema=self.rows['duration'][0]['schema'],prompt_hash=self.signatures['duration'],
                    structured=True,decision=self.rows['duration'][0]['target'],weights='learned',coverage=False,
                    source='adapted',ns=10,digest='d')
        self.assertEqual(pe.audit_trace([call],'fresh',lock,{})['adapted_calls'],{'duration':1})
        with self.assertRaises(ValueError):
            pe.audit_trace([dict(call,source='recorded',ns=0)],'fresh',lock,{('d','learned'):call['decision']})

    def test_exposure_and_grades(self):
        for suite in pe.ACTIVE_PANELS:
            cases,membership,_ = pe.subset(suite,pc.TASKS)
            self.assertTrue(cases)
            self.assertTrue(all(membership.values()))
            self.assertEqual({c['id'] for c in cases},set(membership))
            self.assertTrue(all(set(q)=={'id','turns'} for q in pe.BENCH['questions'](cases)))
            base = controls(suite,cases)
            for task in pc.TASKS:
                subset,_,_ = pe.subset(suite,[task])
                self.assertEqual({c['id'] for c in subset},{key for key,v in membership.items() if task in v})
            if suite=='fresh':
                same=contrasts(cases,dict(base,extension=base['supervised']))['supervised']
                self.assertEqual((same['net'],same['lost_turns'],same['new_incorrect']),(0,[],[]))
