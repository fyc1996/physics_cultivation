import copy,unittest
from prototype.shared_world.tests import test_foundation_practice as fixtures
from prototype.npc_policy import unified_policy as base
try:
    from prototype.npc_policy import unified_dataset_v2 as data
except ImportError:data=None


class CorrectionDataTests(unittest.TestCase):
    def setUp(self):self.assertIsNotNone(data,'correction audit missing')

    def test_original_personal_observation_cannot_be_replaced_with_recomputed_features(self):
        v=fixtures.FoundationPracticeTests().ready().observe('actor.2')
        original=dict(view=v,preferences=dict(preparation=75),plan_before=base.initial_plan(),actual=None)
        row=data.convert(original,dict(kind='base_v5',line=1,group='curated:58311',sha256=base.digest(original)))
        data.match_parent(row,original)
        row['view']['self']['control']+=1
        with self.assertRaisesRegex(ValueError,'parent'):data.match_parent(row,original)

    def test_origin_nonce_and_source_alias_cannot_create_new_worlds(self):
        origin=dict(kind='rollout_v1',source='4-neural',line=2,group='seed:59304',sha256='a'*64)
        data.identity(origin,'train')
        for changes in (dict(nonce=3),dict(source='4-neural.1'),dict(group='seed:59316'),dict(line=True)):
            with self.assertRaises(ValueError):data.identity(dict(origin,**changes),'train')
        with self.assertRaises(ValueError):data.identity(origin,'validation')

    def test_duplicate_exposure_is_not_another_observation(self):
        a=dict(kind='rollout_v1',source='4-neural',line=2,group='seed:59304',sha256='a'*64)
        self.assertEqual(data.identity(a,'train'),data.identity(copy.deepcopy(a),'train'))


if __name__=='__main__':unittest.main()
