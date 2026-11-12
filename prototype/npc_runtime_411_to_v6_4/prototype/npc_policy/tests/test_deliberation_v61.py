from copy import deepcopy
import unittest
from prototype.npc_policy.mind_v61 import Mind
from prototype.npc_policy.deliberation_v61 import adjust, response_estimate


class PersonalChoiceTests(unittest.TestCase):
    def setUp(self):
        self.mind = Mind.create('actor.0', 61)
        self.view = dict(actor='actor.0', at=1000, life_v60=dict(busy=False, contests=[]))
        self.goal = dict(objective='relationships.exchange')
        self.profile = (0., 0., 0., .3, 1., .5, 0., 0.)

    def test_failed_invitation_changes_estimate_only_for_that_person_and_domain(self):
        before = response_estimate(self.view, self.mind, 'actor.1', 'contest')
        self.mind._remember('actor.1', 'interaction', 'contest', 'c/declined', 'declined')
        self.assertLess(response_estimate(self.view, self.mind, 'actor.1', 'contest'), before)
        self.assertEqual(response_estimate(self.view, self.mind, 'actor.2', 'contest'), before)
        self.assertEqual(response_estimate(self.view, self.mind, 'actor.1', 'journey'), before)
        restored = Mind.load(self.mind.dump())
        self.assertEqual(response_estimate(self.view, restored, 'actor.1', 'contest'),
                         response_estimate(self.view, self.mind, 'actor.1', 'contest'))

    def test_personality_changes_cost_and_value_of_same_invitation(self):
        quiet = deepcopy(self.mind)
        outgoing = deepcopy(self.mind)
        quiet.state['traits']['sociability'] = 10
        outgoing.state['traits']['sociability'] = 90
        action = dict(verb='life_invite_contest', terms=dict(to='actor.1'))
        low = adjust(self.view, quiet, self.goal, action, 'actor.1', self.profile)
        high = adjust(self.view, outgoing, self.goal, action, 'actor.1', self.profile)
        self.assertGreater(high[4], low[4])
        growth = adjust(self.view, outgoing, dict(objective='growth.advance'), action, 'actor.1', self.profile)
        self.assertLess(growth[4], high[4])

    def test_received_outcome_is_idempotent_and_never_shared_with_bystander(self):
        case = dict(id='c', status='declined', players=['actor.0','actor.1'])
        observation = dict(self.view, life_v60=dict(contests=[case], events=[dict(actor='actor.1', verb='life_decline_contest', result=dict(contest='c'))]))
        self.mind._observe_outcomes(observation)
        once = deepcopy(self.mind.state['relation_facets'])
        self.mind._observe_outcomes(observation)
        self.assertEqual(once, self.mind.state['relation_facets'])
        bystander = Mind.create('actor.2',61)
        bystander._observe_outcomes(dict(observation, actor='actor.2'))
        self.assertNotIn('actor.1', bystander.state['relation_facets'])

    def test_assent_and_counter_use_same_known_benefit(self):
        from prototype.shared_world.world_v61 import SocialWorld
        from prototype.npc_policy.brain_v61 import Evidence, utility
        from prototype.shared_world.cultivation_runtime_v61 import MindRuntime
        from prototype.npc_policy.policy_v55 import Teacher
        w=SocialWorld.fixture(count=4,seed=61,variant='workshops')
        r=w.command('comparison','actor.0','journey_propose',to='actor.1',quantity=10,ttl=3600)
        self.assertTrue(r['accepted'],r)
        runtime=MindRuntime(w,Teacher())
        context=runtime.context('actor.1')
        mind=runtime.minds['actor.1']
        mind.observe(context)
        goal=next(g for g in mind.state['personal_goals'] if g['objective']=='cooperation.produce')
        def profile(decision,**changes):
            terms=dict(proposal=r['reference'],version=1,decision=decision,**changes)
            row=dict(target='actor.0',objective='cooperation.produce',
                     action=dict(verb='journey_respond',terms=terms),facts54={})
            return Evidence(context['observation'],mind).profile(goal,row=row)
        accepted=profile('accept')
        counter=profile('counter',quantity=9)
        self.assertGreaterEqual(utility(accepted),utility(counter))

    def test_own_refusal_does_not_lower_other_persons_willingness(self):
        self.mind._observe_outcomes(dict(self.view, life_v60=dict(
            contests=[dict(id='c',status='declined',players=['actor.1','actor.0'])],
            events=[dict(actor='actor.0',verb='life_decline_contest',result=dict(contest='c'))])))
        self.assertEqual(.5,response_estimate(self.view,self.mind,'actor.1','contest'))

    def test_distinct_ttls_have_distinct_actual_terms_inputs(self):
        import numpy as np
        from prototype.npc_policy.policy_v61 import existing_features
        rows=[dict(action=dict(verb='journey_propose',terms=dict(ttl=t)),facts54={})
              for t in (1800,3600)]
        features=[existing_features(dict(objective='cooperation.produce'),'journey_propose',r,
                                    (0.,0.,0.,.5,1.,.5,0.,0.),None) for r in rows]
        self.assertFalse(np.array_equal(*features))
