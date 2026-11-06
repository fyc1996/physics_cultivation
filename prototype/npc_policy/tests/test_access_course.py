import copy,tempfile,unittest
from pathlib import Path
import numpy as np
try:
    from prototype.npc_policy import unified_dataset_v4 as course
except ImportError:course=None

class AccessCourseTests(unittest.TestCase):
    def setUp(self):self.assertIsNotNone(course,'complete v4 training course missing')
    def test_actual_seeded_script_replays_and_covers_busy_unknown_and_release(self):
        rows,trace=course.scripted(65111);observed=course.replay(trace)
        self.assertTrue(rows);self.assertGreaterEqual(len(observed),10)
        facts=[f for r in rows for f in (course.policy.access.facts(r['view'],q) for q in r['candidates']) if f['applicable']]
        self.assertTrue(any(f['occupancy']=='KNOWN_BUSY' for f in facts));self.assertTrue(any(f['occupancy']=='UNKNOWN' for f in facts));self.assertTrue(any(f['latest_release_at'] is not None for f in facts))
        changed=copy.deepcopy(trace);next(x for x in changed if x['op']=='observe')['view']['self']['money']+=1
        with self.assertRaises(ValueError):course.replay(changed)
    def test_tensor_label_mask_and_full_raw_binding_reject_tampering(self):
        rows,_=course.scripted(65112);rows=rows[:3];a=course.arrays(rows);course.check_arrays(a,rows)
        for name in ('x','p','mask','acceptable'):
            b={k:v.copy() for k,v in a.items()};b[name].flat[0]=not b[name].flat[0] if b[name].dtype==np.bool_ else b[name].flat[0]+1
            with self.subTest(name=name),self.assertRaises(ValueError):course.check_arrays(b,rows)
        with self.assertRaises(ValueError):course.check_arrays(a,rows[:-1])
    def test_parent_metadata_preserves_augmentation_and_repeat(self):
        rows,_=course.scripted(65113);raw=copy.deepcopy(rows[0]);raw.update(preference_augmentation=True,exposure_repeat=4,inherited_preference_augmentation=True,inherited_exposure_repeat=True)
        r=course.convert_parent(raw,19)
        for key in ('origin','preference_augmentation','exposure_repeat','inherited_preference_augmentation','inherited_exposure_repeat'):self.assertEqual(r['parent_metadata'][key],raw[key])
        self.assertEqual(r['origin']['line'],19);self.assertEqual(len(r['features'][0]),148)
    def test_physical_seed_aliases_and_registered_split_are_not_independent(self):
        with self.assertRaises(ValueError):course.check_groups({'train':['budget:65111'],'validation':['seed:65111']})
        course.check_groups({'train':['access:65111'],'validation':['access:65211']})
        with self.assertRaises(ValueError):course.fixture_identity(65111,'validation')
    def test_old_parent_manifest_is_fixed_not_self_signed(self):
        self.assertEqual(course.parent_manifest()['policy_manifest']['feature_count'],144)
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as d:
            p=Path(d)/'fake';p.write_bytes(b'first');h=course.sha(p);p.write_bytes(b'new')
            with self.assertRaises(ValueError):course.bound_bytes(p,h)

if __name__=='__main__':unittest.main()
