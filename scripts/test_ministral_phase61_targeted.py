"""Offline checks for the Phase 6.1 two-continuation trial."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import check_ministral_phase61_targeted as check


def reply(key, text, stop='stop'):
    return dict(id=key, answer=text, stop=stop)


class Activation(TestCase):
    def test_guard(self):
        activate = check.run.activates
        candidate = reply('x', 'What is the carton size?')
        defer = reply('x', 'Check the packaging.')
        self.assertTrue(activate(defer, candidate, 'guarded'))
        for text in ['You need two.', 'Check the pack size?', "I can't submit a purchase."]:
            self.assertFalse(activate(reply('x', text), candidate, 'guarded'))
        for text in ['Send it.', 'Who? Where?', 'Very ' * 26 + 'large?']:
            self.assertFalse(activate(defer, reply('x', text), 'question'))
        self.assertFalse(activate(defer, dict(candidate, stop='length'), 'question'))

    def test_history(self):
        old = [reply('x.opening', 'Check size.'), reply('x.a', '12.'), reply('x.b', '4.'),
               reply('x.direct', '18.')]
        new = [reply('x.opening', 'How many?'), reply('x.a', '18.'), reply('x.b', '8.'),
               reply('x.direct', 'How many?')]
        chosen, switched = check.select(old, new, 'guarded')
        self.assertEqual(switched, ['x'])
        self.assertEqual(list(chosen.values()), new[:3] + old[3:])


class Evidence(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = check.run.inputs()
        cls.data = check.read(check.RESULT)
        cls.review = check.read(check.REVIEW)

    def test_paths(self):
        groups, flows, *_ = self.inputs
        self.assertEqual(len(groups), 48)
        self.assertEqual(sum(map(len, groups.values())), 72)
        self.assertEqual(len(flows), 12)
        for group in groups.values():
            if len(group) == 2:
                self.assertEqual(group[0][0], group[1][0])
                self.assertNotEqual(group[0][1][1], group[1][1][1])

    def test_replay(self):
        check.verify(self.data)
        self.assertEqual(check.compare(self.data, self.review), check.read(check.ROOT / 'scores.json'))

    def test_truncated_live_set(self):
        data = deepcopy(self.data)
        data['flows']['specialist']['zone']['branches'].pop()
        with patch.object(check.run, 'inputs', return_value=self.inputs):
            with self.assertRaises(ValueError):
                check.verify(data)

    def test_corrupt_gradient_record(self):
        data = deepcopy(self.data)
        data['trace']['steps'][0]['loss'] += 1
        with patch.object(check.run, 'inputs', return_value=self.inputs):
            with self.assertRaisesRegex(ValueError, 'branch evidence'):
                check.verify(data)

    def test_locked_review(self):
        revised = deepcopy(self.review)
        revised['decisions'][next(iter(check.known()))] = 'pass'
        with self.assertRaisesRegex(ValueError, 'earlier decision'):
            check.compare(self.data, revised)

class FollowupTests(TestCase):
    @classmethod
    def setUpClass(cls):
        import check_ministral_phase61_followup as follow
        cls.follow = follow
        cls.evidence = follow.read(follow.RESULT)
        cls.source = check.read(check.RESULT)
        cls.grades = follow.read(follow.REVIEW)
        cls.inputs = follow.trial.inputs()

    def test_followup_scores_and_retention(self):
        with patch.object(self.follow.trial, 'inputs', return_value=self.inputs):
            stats = self.follow.compare(self.evidence, self.source, self.grades)
        self.assertEqual(stats, check.read(check.ROOT / 'followup-scores.json'))
        for section in check.SPLITS:
            self.assertEqual(stats[section]['lost'], [])
        base = check.read(check.ROOT / 'scores.json')
        self.assertGreater(stats['development']['ask'], base['development']['baseline']['ask'])
        self.assertGreater(len(stats['flows']['complete']), len(base['flows']['baseline']['complete']))

    def test_unapproved_switch(self):
        data = deepcopy(self.evidence)
        data['outputs']['unknown.1'] = reply('unknown.1', 'What happened?')
        with patch.object(self.follow.trial, 'inputs', return_value=self.inputs):
            with self.assertRaisesRegex(ValueError, 'Unexpected output'):
                self.follow.apply(data, self.source)

