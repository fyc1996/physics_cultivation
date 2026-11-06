import copy,gzip,json,tempfile,unittest
from pathlib import Path
from prototype.shared_world.tests import test_foundation_practice as fixtures
from prototype.npc_policy import unified_policy_v3 as policy
try:
    from prototype.npc_policy import unified_dataset_v3 as course
except ImportError:course=None

class BudgetCourseTests(unittest.TestCase):
    def setUp(self):self.assertIsNotNone(course,'budget course missing')
    def test_origin_alias_extra_metadata_and_boolean_line_rejected(self):
        origin=dict(kind='rollout_v2',line=2,group='seed:60416',sha256='a'*64)
        course.identity(origin,'train')
        for changes in (dict(nonce=1),dict(kind='rollout_v2.1'),dict(line=True),dict(group='seed:60404')):
            with self.assertRaises(ValueError):course.identity(dict(origin,**changes),'train')
        with self.assertRaises(ValueError):course.identity(origin,'validation')
    def test_recomputed_features_do_not_authorize_fabricated_personal_K(self):
        v=fixtures.FoundationPracticeTests().world().observe('actor.2');raw=dict(view=v,preferences=dict(preparation=75),plan_before=policy.initial_plan(),actual=None)
        row=copy.deepcopy(raw);course.match_original(row,raw)
        row['view']['self']['money']+=2
        with self.assertRaises(ValueError):course.match_original(row,raw)
    def test_only_registered_preference_counterfactuals_are_allowed(self):
        original=dict(view={},preferences=dict(preparation=75),plan_before={},actual=None)
        changed=copy.deepcopy(original);changed['preferences']=dict(preparation=90,standing_access=True);changed['preference_augmentation']=True
        course.match_original(changed,original)
        changed['preferences']['money']=100
        with self.assertRaises(ValueError):course.match_original(changed,original)

    def test_actual_fixture_logs_every_observation_needed_for_exact_replay(self):
        _,steps=course.scripted(62111,'short')
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'fixture.jsonl.gz'
            with gzip.open(path,'wt',encoding='utf-8') as f:
                for row in steps:f.write(json.dumps(row)+'\n')
            self.assertTrue(course.replay_script(path))

    def test_original_world_group_cannot_be_aliased_within_training_split(self):
        raw=dict(view={},preferences=dict(preparation=75),plan_before={},actual=None,origin=dict(group='seed:58216'))
        changed=copy.deepcopy(raw)
        changed['origin']=dict(kind='course_v2',line=1,group='seed:59304',sha256='a'*64)
        course.identity(changed['origin'],'train')
        with self.assertRaises(ValueError):course.match_original(changed,raw)

    def test_inherited_exposure_rows_are_one_original_observation(self):
        source=dict(source='scripted_actual_fixture',world_group='curated:58311',line=5)
        v5={10:dict(origin=source),20:dict(origin=copy.deepcopy(source))}
        base={1:dict(origin=dict(kind='base_v5',line=10)),2:dict(origin=dict(kind='base_v5',line=20))}
        a=dict(kind='course_v2',line=1,group='curated:58311')
        b=dict(kind='course_v2',line=2,group='curated:58311')
        self.assertEqual(course.physical_key(a,base,v5),course.physical_key(b,base,v5))

    def test_inherited_counterfactual_and_repeat_markers_remain_explicit(self):
        o=dict(kind='course_v2',line=1)
        base={1:dict(origin=dict(kind='base_v5',line=10),exposure_repeat=7)}
        v5={10:dict(preference_augmentation=True)}
        f=course.inherited_flags(o,base,v5)
        self.assertTrue(f['inherited_preference_augmentation']);self.assertTrue(f['inherited_exposure_repeat'])

if __name__=='__main__':unittest.main()
