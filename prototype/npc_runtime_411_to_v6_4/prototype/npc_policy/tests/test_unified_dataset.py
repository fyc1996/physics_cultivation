import copy,unittest
from prototype.shared_world.tests import test_foundation_practice as fixtures
from prototype.npc_policy import unified_policy as policy
try:
    from prototype.npc_policy import unified_dataset as dataset
except ImportError:dataset=None


class UnifiedDatasetTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(dataset,'unified course missing');self.h=fixtures.FoundationPracticeTests()

    def record(self):
        w=self.h.ready();v=w.observe('actor.2')
        return dataset.record(v,dict(preparation=75),policy.initial_plan(),dict(world_group='unit-only',source='actual_unit_fixture',line=1),None)

    def test_record_independent_reencoding_and_multiple_answers(self):
        r=self.record();dataset.audit_record(r);self.assertGreater(sum(r['acceptable']),1)

    def test_altered_feature_or_target_rejected_even_after_transport(self):
        for field in ('features','probability','acceptable'):
            r=self.record()
            if field=='features':r[field][0][0]+=1
            elif field=='probability':r[field][0]+=.1
            else:r[field]=[False]*len(r[field])
            with self.assertRaises(ValueError):dataset.audit_record(r)

    def test_hidden_truth_not_allowed_in_personal_input(self):
        r=self.record();r['view']['self']['meridians']=80
        with self.assertRaises(ValueError):dataset.audit_record(r)

    def test_actual_receipt_is_outside_inputs_and_does_not_change_target(self):
        r=self.record();old=copy.deepcopy(r);r['actual']=dict(action=['practice_foundation',{}],receipt=dict(accepted=False,reason='body_not_ready'))
        dataset.audit_record(r);self.assertEqual(r['features'],old['features']);self.assertEqual(r['probability'],old['probability'])

    def test_group_overlap_rejected_including_derived_branch(self):
        with self.assertRaises(ValueError):dataset.audit_groups({'train':['seed:58216'],'validation':['seed:58216']})
        dataset.audit_groups({'train':['seed:58216'],'validation':['seed:58232']})

    def test_recomputed_fake_input_still_rejected_by_actual_origin(self):
        r=self.record();raw=dict(view=copy.deepcopy(r['view']),preferences=r['preferences'],plan_before=r['plan_before'],action=None,receipt=None)
        r['actual']=dict(action=None,receipt=None);r['origin']['row_sha256']=policy.digest(raw)
        dataset.audit_parent_row(r,raw,'unit-only')
        changed=copy.deepcopy(r['view']);changed['self']['money']+=1
        forged=dataset.record(changed,r['preferences'],r['plan_before'],r['origin'],r['actual'])
        dataset.audit_record(forged)
        with self.assertRaises(ValueError):dataset.audit_parent_row(forged,raw,'unit-only')

    def test_repeating_one_information_frame_cannot_pass_admission(self):
        c=dict(stages={k:64 for k in dataset.NEEDED},unique_observations={'information':1},multi_answer_frames=10,actual_failed_practice_frames=1)
        self.assertFalse(dataset.admitted({'train':c,'validation':c}))
        c['unique_observations']['information']=8;self.assertTrue(dataset.admitted({'train':c,'validation':c}))

if __name__=='__main__':unittest.main()
