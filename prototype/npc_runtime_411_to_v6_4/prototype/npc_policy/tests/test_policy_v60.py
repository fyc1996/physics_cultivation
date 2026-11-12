from copy import deepcopy
import importlib
import unittest

import numpy as np

from prototype.npc_policy import plans_v56
from prototype.npc_policy.mind_v55 import Mind as PreviousMind
from prototype.npc_policy.policy_v55 import Teacher
from prototype.shared_world.cultivation_runtime_v57 import MindRuntime, SocialWorld
from prototype.shared_world.interaction_world_v60 import InteractionWorld


A, B = 'actor.0', 'actor.1'


class GroundedChoices(unittest.TestCase):
    def setUp(self):
        self.world = SocialWorld.fixture(count=4, seed=135, variant='market')
        self.runtime = MindRuntime(self.world, Teacher())

    def module(self, name):
        module = 'prototype.npc_policy.' + name
        self.assertIsNotNone(importlib.util.find_spec(module), module)
        return importlib.import_module(module)

    def observe(self, mind):
        context = self.runtime._context(self.world.observe(A))
        mind.observe(context)
        return context['observation']

    def test_scroll_goal_counts_only_completed_learning_and_has_proof(self):
        Mind = self.module('mind_v60').Mind
        goals = self.module('goals_v60')
        mind = Mind.create(A, 135)
        prior = self.observe(mind)
        scroll = prior['cultivation']['scrolls'][0]
        focus = next(g for g in mind.state['personal_goals'] if g['objective'] == 'learning.skill')
        self.assertIn(scroll['id'], focus['desired_state']['alternatives'])
        self.assertTrue(self.world.command('study', A, 'cultivation_study', scroll=scroll['id'])['accepted'])
        running = self.observe(mind)
        self.assertEqual(goals.amount('learning.skill', running), goals.amount('learning.skill', prior))
        self.assertNotEqual(focus['status'], 'completed')
        self.world.advance(scroll['seconds'])
        after = self.observe(mind)
        self.assertEqual(goals.amount('learning.skill', after) - goals.amount('learning.skill', prior), 1)
        self.assertEqual(focus['status'], 'completed')
        self.assertIn(scroll['id'], focus['completion_evidence'][0]['references'])
        self.assertEqual(PreviousMind.load(mind.dump()).dump(), mind.dump())

    def test_discovery_progress_requires_a_new_location(self):
        Mind = self.module('mind_v60').Mind
        goals = self.module('goals_v60')
        mind = Mind.create(A, 135)
        prior = self.observe(mind)
        receipt = self.world.command('revisit', A, 'travel', place='valley')
        self.assertTrue(receipt['accepted'], receipt)
        self.world.advance(300)
        revisited = self.observe(mind)
        self.assertEqual(goals.amount('exploration.discover', revisited), goals.amount('exploration.discover', prior))
        receipt = self.world.command('discover', A, 'travel', place='fields')
        self.assertTrue(receipt['accepted'], receipt)
        self.world.advance(300)
        ending = self.observe(mind)
        self.assertEqual(goals.amount('exploration.discover', ending) - goals.amount('exploration.discover', prior), 1)

    def test_affairs_context_is_bounded_deterministic_and_sensitive_to_fact_changes(self):
        Mind = self.module('mind_v60').Mind
        brain = self.module('brain_v60')
        mind = Mind.create(A, 135)
        view = self.observe(mind)
        state = plans_v56.create()
        goals = mind.state['personal_goals']
        one = dict(kind='mediation', state='awaiting_review', deadline=view['at']+300,
                   role='mediator', participants=[A, B], basis=dict(remaining=3))
        two = dict(kind='agreement', state='working', deadline=view['at']+600,
                   role='recipient', participants=[A, B], basis=dict(subject='teaching'))
        source = dict(view, affairs={'case.x': one, 'agreement.y': two})
        renamed = dict(view, affairs={'agreement.w': two, 'case.z': one})
        a, b = (brain.inputs(v, mind, state, goals) for v in (source, renamed))
        for key in a:
            np.testing.assert_array_equal(a[key], b[key], err_msg=key)
        self.assertEqual(a['goals'].shape, (len(goals), 32))
        self.assertEqual(a['plans'].shape, (len(goals), 16))
        changed = dict(view, affairs={'case.x': dict(one, state='payment_observed'), 'agreement.y': two})
        self.assertFalse(np.array_equal(a['entities'], brain.inputs(changed, mind, state, goals)['entities']))

    def test_viable_route_is_visible_among_inferior_terms(self):
        Mind = self.module('mind_v60').Mind
        brain = self.module('brain_v60')
        mind = Mind.create(A, 135)
        view = self.observe(mind)
        goal = next(g for g in mind.state['personal_goals'] if g['objective'] == 'learning.skill')
        target = view['cultivation']['scrolls'][0]['id']
        study = dict(action=dict(verb='cultivation_study', terms=dict(scroll=target)),
                     target=target, objective=goal['objective'], facts54=dict(progress=1, time=.01))
        unsuitable = dict(study, facts54=dict(progress=0, time=.9, cost=.9, risk=1))
        a = brain.route_values(view, mind, goal, 'cultivation_study', [study], [], 'replan')
        b = brain.route_values(view, mind, goal, 'cultivation_study', [unsuitable]*20+[study], [], 'replan')
        self.assertEqual(a[1:], b[1:])

    def test_native_numeric_room_is_not_an_affair_reference(self):
        Mind = self.module('mind_v60').Mind
        brain = self.module('brain_v60')
        mind = Mind.create(A, 135)
        view = self.observe(mind)
        row = dict(target=2, action=dict(verb='read_label', terms=dict(lot='lot.saved')))
        self.assertEqual({'lot.saved'}, brain.Evidence(view, mind).linked(row=row))

    def test_topic_facets_use_proof_and_conduct_without_conversation_credit(self):
        Mind = self.module('mind_v60').Mind
        mind = Mind.create(A, 135)
        context = self.runtime._context(self.world.observe(A))
        view = context['observation']
        view['social_rules'] = dict(verifications=[dict(id='check.1', claim='claim.1', proof='proof.1',
            subject=B, topic='skills', compared_at=view['at'], outcome='differs_from_snapshot')],
            conduct=[dict(id='result.1', obligation='debt.1', actor=B, other=A, at=view['at'],
                          outcome='repaid', amount=2)])
        mind.observe(context)
        facets = mind.state['relation_facets'][B]
        self.assertEqual(facets['topics']['verification']['skills'][-1]['outcome'], 'differs_from_snapshot')
        self.assertEqual(facets['topics']['conduct']['agreement'][-1]['reference'], 'result.1')
        old = deepcopy(facets)
        mind.observe(context)
        self.assertEqual(mind.state['relation_facets'][B], old)

    def test_journey_credit_requires_completion_and_own_contribution(self):
        goals = self.module('goals_v60')
        world = InteractionWorld.fixture(count=4, seed=60, variant='workshops')

        def submit(actor, verb, **terms):
            receipt = world.command(f'{verb}.{actor}', actor, verb, **terms)
            self.assertTrue(receipt['accepted'], receipt)
            return receipt['reference']

        key = submit(A, 'journey_propose', to=B, quantity=10, ttl=3600)
        submit(B, 'journey_respond', proposal=key, version=1, decision='accept')
        for actor in (A, B):
            submit(actor, 'travel', place='fields')
        world.advance(300)
        for actor in (A, B):
            submit(actor, 'journey_check_in', agreement=key)
        works = {actor: submit(actor, 'gather', source='dew.spring_bank', quantity=10) for actor in (A, B)}
        world.advance(300)
        submit(A, 'journey_contribute', agreement=key, work=works[A])
        self.assertEqual(goals.amount('cooperation.produce', world.observe(A)), 0)
        submit(B, 'journey_contribute', agreement=key, work=works[B])
        after = world.observe(A)
        self.assertEqual(goals.amount('cooperation.produce', after), 10)
        wrong_owner = deepcopy(after)
        del wrong_owner['interaction_v60']['agreements'][0]['contributions'][A]
        self.assertEqual(goals.amount('cooperation.produce', wrong_owner), 0)
        self.assertEqual(goals.amount('cooperation.produce', world.observe('actor.2')), 0)

    def test_offsite_breakthrough_lists_travel_and_uses_the_known_passage(self):
        Mind = self.module('mind_v60').Mind
        policy = self.module('policy_v60')
        brain = self.module('brain_v60')
        mind = Mind.create(A, 135)
        context = self.runtime._context(self.world.observe(A))
        mind.observe(context)
        growth = next(g for g in mind.state['personal_goals'] if g['objective'] == 'growth.advance')
        gap = next(r for r in growth['believed_gap'] if r['kind'] == 'breakthrough_location')
        self.assertEqual((gap['reference'], gap['state']), ('valley', 'available'))
        view = context['observation']
        blocked = dict(action=dict(verb='start_with_lots', terms=dict(inputs=[])))
        self.assertFalse(policy._local(blocked, view))
        travel = dict(action=dict(verb='travel', terms=dict(place='valley')), target='valley',
                      objective='exploration.discover', facts54=dict(time=300/86400))
        self.assertGreater(brain.Evidence(view, mind).profile(growth, row=travel)[4], .5)

    def test_failed_offers_reopen_with_relevant_personal_evidence_or_review_time(self):
        policy = self.module('policy_v60')
        refusal = dict(author=A, to=B, kind='teaching', status='declined', responded_at=100,
                       terms=dict(recipe='proc.medium1', teacher=B, seconds=3600, fee=0))
        cancellation = dict(parties=[A, B], status='cancelled', closed_at=120,
                            destination='fields', quantity=10)
        view = dict(actor=A, at=150, society=dict(proposals=[refusal]), interactions=dict(evidence=[]),
                    interaction_v60=dict(agreements=[cancellation], news=[]))
        expected_society = {(B, 'teaching', 'proc.medium1', B)}
        expected_journeys = {(B, 10)}
        self.assertEqual((expected_society, expected_journeys), policy._recent_failed_offers(view))
        view['interactions']['evidence'].extend([
            dict(subject=B, to='actor.2', topic='skills', at=140),
            dict(subject=B, to=A, topic='money', at=140),
        ])
        self.assertEqual((expected_society, expected_journeys), policy._recent_failed_offers(view))
        view['interactions']['evidence'].append(dict(subject=B, to=A, topic='skills', at=145))
        self.assertEqual((set(), expected_journeys), policy._recent_failed_offers(view))
        view['interaction_v60']['news'].append(dict(subject=B, place='fields', observed_at=115))
        self.assertEqual((set(), expected_journeys), policy._recent_failed_offers(view))
        view['interaction_v60']['news'].append(dict(subject=B, place='fields', observed_at=147))
        self.assertEqual((set(), set()), policy._recent_failed_offers(view))
        view['interactions']['evidence'].clear()
        view['interaction_v60']['news'].clear()
        view['at'] = cancellation['closed_at'] + policy.OFFER_REVIEW_SECONDS
        self.assertEqual((set(), set()), policy._recent_failed_offers(view))

