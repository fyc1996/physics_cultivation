"""Full loader regressions for admission, including properly rehashed artifacts."""
import copy,gzip,json,shutil,tempfile,unittest
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
from prototype.npc_policy import unified_dataset as course
from prototype.npc_policy import unified_policy as policy


@unittest.skipUnless((course.PARENT/'final-verification.json').exists(),'requires retained audited D7.2B parent traces')
class UnifiedAdmissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.base=Path(cls.temp.name)/'base';course.build(cls.base,per_stage=8)

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def mutate(self,folder,mode):
        root=Path(folder)/'corpus';shutil.copytree(self.base,root)
        with gzip.open(root/'train.jsonl.gz','rt',encoding='utf-8') as f:rows=[json.loads(line) for line in f]
        with np.load(root/'train.npz') as f:arrays={k:f[k].copy() for k in f.files}
        m=json.loads((root/'manifest.json').read_text(encoding='utf-8'));old_fail=m['coverage']['train']['actual_failed_practice_frames']
        if mode=='nonce':
            indices=[i for i,r in enumerate(rows) if course.stage(r['view'])=='information'];first=indices[0]
            original=copy.deepcopy(rows[first]);original_arrays={k:v[first].copy() for k,v in arrays.items()}
            for i in indices:
                rows[i]=copy.deepcopy(original);rows[i]['origin']['unused_nonce']=i
                for k in arrays:arrays[k][i]=original_arrays[k]
        else:
            kept=[i for i,r in enumerate(rows) if not any(e['kind']=='PracticeEnded' and e.get('measurement',900)<900 for e in r['view']['events'])]
            rows=[rows[i] for i in kept];arrays={k:v[kept] for k,v in arrays.items()}
        with gzip.open(root/'train.jsonl.gz','wt',encoding='utf-8') as f:
            for r in rows:f.write(json.dumps(r)+'\n')
        np.savez_compressed(root/'train.npz',**arrays)
        stages=Counter();unique=defaultdict(set);verbs=Counter()
        for r in rows:
            bucket=course.stage(r['view']);stages[bucket]+=1;unique[bucket].add(policy.digest(r['origin']))
            verbs.update(c['action'][0] for c in r['candidates'] if c['action'])
        coverage=m['coverage']['train'];coverage.update(decisions=len(rows),stages=dict(stages),unique_observations={k:len(v) for k,v in unique.items()},
            candidate_verbs=dict(verbs),multi_answer_frames=sum(sum(r['acceptable'])>1 for r in rows),
            training_exposure_repeats=sum('exposure_repeat' in r for r in rows),
            actual_failed_practice_frames=old_fail,file_sha256=course.sha(root/'train.npz'),raw_sha256=course.sha(root/'train.jsonl.gz'))
        m['groups']['train']=sorted({r['origin']['world_group'] for r in rows});course.dump(root/'manifest.json',m)
        return root

    def test_nonce_does_not_turn_one_genuine_observation_into_many(self):
        with tempfile.TemporaryDirectory() as d:
            root=self.mutate(d,'nonce')
            with self.assertRaises(ValueError):course.load_checked(root,'train')

    def test_stale_failure_count_does_not_admit_removed_feedback_examples(self):
        with tempfile.TemporaryDirectory() as d:
            root=self.mutate(d,'remove-failures')
            with self.assertRaises(ValueError):course.load_checked(root,'train')

    def test_integer_mask_rejected_before_gpu_operations(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'corpus';shutil.copytree(self.base,root)
            with np.load(root/'train.npz') as f:arrays={k:f[k].copy() for k in f.files}
            arrays['mask']=arrays['mask'].astype(np.uint8);np.savez_compressed(root/'train.npz',**arrays)
            manifest=json.loads((root/'manifest.json').read_text(encoding='utf-8'));manifest['coverage']['train']['file_sha256']=course.sha(root/'train.npz');course.dump(root/'manifest.json',manifest)
            with self.assertRaises(ValueError):course.load_checked(root,'train')


class OriginSchemaTests(unittest.TestCase):
    def test_canonical_identity_rejects_aliases_and_extra_metadata(self):
        original=dict(world_group='curated:58321',source='scripted_information_fixture.58321',line=1)
        self.assertEqual(course.observation_id(original),course.observation_id(dict(original)))
        for bad in [dict(original,unused_nonce=1),dict(original,source='scripted_information_fixture.058321'),dict(original,line=True)]:
            with self.assertRaises(ValueError):course.observation_id(bad)

if __name__=='__main__':unittest.main()
