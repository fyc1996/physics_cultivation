import unittest
from prototype.shared_world.tests import test_foundation_practice as fixtures
try:
    from prototype.npc_policy import foundation_policy as policy
except ImportError:policy=None


class FoundationPolicyTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(policy,'foundation policy missing');self.helper=fixtures.FoundationPracticeTests()

    def test_owner_may_grant_reusable_consent_before_long_action(self):
        w=self.helper.world();a,_,_=policy.choose(w.observe('actor.1'),dict(preparation=100,standing_access=True),{})
        self.assertEqual(a[0],'publish_practice')
        w.command('publish','actor.1',a[0],**a[1]);a,_,_=policy.choose(w.observe('actor.1'),dict(preparation=100,standing_access=True),{})
        self.assertEqual(a[0],'grant_access')

    def test_segment_preference_keeps_per_use_consent_available(self):
        w=self.helper.world(False);a,_,_=policy.choose(w.observe('actor.1'),dict(preparation=0,standing_access=False),{})
        self.assertNotEqual(a[0],'grant_access')

    def test_explicit_delegation_preference_is_independent_of_breakthrough_preparation(self):
        w=self.helper.world(False);a,_,_=policy.choose(w.observe('actor.1'),dict(preparation=0,standing_access=True),{})
        self.assertEqual(a[0],'grant_access')

    def test_use_only_actual_known_authorization(self):
        w=self.helper.world();self.helper.grant(w)
        a,_,_=policy.choose(w.observe('actor.2'),dict(preparation=100,standing_access=True),{})
        self.assertEqual(a[0],'use_access')

    def test_theory_complete_without_source_stays_blocked(self):
        w=self.helper.world(False);self.helper.theory(w)
        a,_,p=policy.choose(w.observe('actor.2'),dict(preparation=100),{})
        self.assertIsNone(a);self.assertEqual(p['status'],'operational_source_unavailable')

    def test_practice_uses_acquired_procedure_and_actual_tool_capacity(self):
        w=self.helper.ready();v=w.observe('actor.2');a,_,_=policy.choose(v,dict(preparation=100),{})
        self.assertEqual(a[0],'practice_foundation');self.assertEqual(a[1]['pulse'],v['practice']['procedure'][a[1]['exercise']]['pulse'])
        v['practice']['tool_occupied']=v['practice']['tool_capacity'];a,_,p=policy.choose(v,dict(preparation=100),{})
        self.assertIsNone(a);self.assertEqual(p['status'],'wait_for_real_calibrator')

    def test_personal_preference_can_train_control_before_practice(self):
        w=self.helper.ready();a,_,_=policy.choose(w.observe('actor.2'),dict(preparation=20),{})
        self.assertEqual(a[0],'train_control')

    def test_committed_practice_suppresses_nonurgent_wakes(self):
        w=self.helper.ready();v=w.observe('actor.2');a,_,_=policy.choose(v,dict(preparation=100),{})
        self.assertEqual(policy.watch_kinds(v,a,dict(accepted=True)),[])

    def test_learned_independent_growth_does_not_require_reopening_source(self):
        w=self.helper.ready();v=w.observe('actor.2');v['self'].update(chapter_learned=True,control=20)
        v['practice']['sources']=[];a,_,_=policy.choose(v,dict(preparation=100),{})
        self.assertEqual(a[0],'cultivate')

if __name__=='__main__':unittest.main()
