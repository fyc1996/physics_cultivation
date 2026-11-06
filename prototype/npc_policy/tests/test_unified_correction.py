import unittest
from prototype.shared_world.tests import test_foundation_practice as fixtures
from prototype.npc_policy import unified_policy as base
try:
    from prototype.npc_policy import unified_policy_v2 as corrected
except ImportError:corrected=None


class UnifiedCorrectionTests(unittest.TestCase):
    def setUp(self):self.assertIsNotNone(corrected,'correction protocol missing');self.h=fixtures.FoundationPracticeTests()

    def test_visible_goal_requirement_does_not_cap_physical_control(self):
        w=self.h.ready();v=w.observe('actor.2');v['self']['control']=70
        p=dict(base.initial_plan(),active_goal='control');pref=dict(preparation=75);c=corrected.options(v,pref,p);x=corrected.encode(v,pref,p,c)
        self.assertTrue(any(q['action'] and q['action'][0]=='train_control' for q in c))
        self.assertTrue((x[:,corrected.FEATURES.index('growth_control_requirement_met')]==1).all())
        prob,_=corrected.targets(v,pref,p,c);self.assertEqual(c[int(prob.argmax())]['action'][0],'practice_foundation')

    def test_unlearned_current_volume_does_not_reveal_its_requirement(self):
        w=self.h.world();v=w.observe('actor.2');pref=dict(preparation=75);p=base.initial_plan();c=corrected.options(v,pref,p);x=corrected.encode(v,pref,p,c)
        self.assertTrue((x[:,corrected.FEATURES.index('growth_control_requirement_known')]==0).all())

    def test_repeatable_consent_and_horizon_are_encoded_as_known_properties(self):
        w=self.h.world(False);v=w.observe('actor.1');pref=dict(preparation=0,standing_access=True);p=base.initial_plan();c=corrected.options(v,pref,p);x=corrected.encode(v,pref,p,c)
        grant=next(i for i,q in enumerate(c) if q['action'] and q['action'][0]=='grant_access');single=next(i for i,q in enumerate(c) if q['action'] and q['action'][0]=='post_reading')
        self.assertEqual(x[grant,corrected.FEATURES.index('repeatable_access')],1);self.assertEqual(x[single,corrected.FEATURES.index('repeatable_access')],0)
        self.assertGreater(x[grant,corrected.FEATURES.index('consent_horizon')],x[single,corrected.FEATURES.index('consent_horizon')])

    def test_known_full_seats_allow_attempt_but_make_waiting_reasonable(self):
        w=self.h.ready();v=w.observe('actor.2');v['self'].update(chapter_learned=True,control=20)
        v['preparation']['ordinary_occupied']=v['preparation']['ordinary_capacity'];p=dict(base.initial_plan(),active_goal='growth');pref=dict(preparation=75)
        c=corrected.options(v,pref,p);prob,_=corrected.targets(v,pref,p,c)
        self.assertTrue(any(q['action'] and q['action'][0]=='cultivate' for q in c));self.assertIsNone(c[int(prob.argmax())]['action'])

if __name__=='__main__':unittest.main()
