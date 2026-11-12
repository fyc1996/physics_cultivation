"""Verify sealed v1, all encoded data, split ownership and native seed replays."""
import gzip
import hashlib
import json
import numpy as np
from experiment import ROOT,BASE,DIM,Environment,make_scenario,initialize,encode,candidates


def run():
    baseline=json.loads((ROOT/'baseline_snapshot.json').read_text())
    for name,expected in baseline.items():assert hashlib.sha256((BASE/name).read_bytes()).hexdigest()==expected,name
    groups=json.loads((ROOT/'data/splits.json').read_text())['seeds'];seen=set();signatures=set();replays=0;total=0
    for split,seeds in groups.items():
        assert not seen.intersection(seeds);seen.update(seeds)
        with np.load(ROOT/f'data/{split}.npz') as f:x,p,u,mask=[f[k] for k in ('x','p','u','mask')]
        positions=[0,len(seeds)//2,len(seeds)-1];replay_rows={}
        with gzip.open(ROOT/f'data/{split}.jsonl.gz','rt',encoding='utf-8') as f:
            for i,line in enumerate(f):
                row=json.loads(line);assert row['seed']==seeds[i]
                n=len(row['candidates']);a=np.asarray(encode(row['view'],row['candidates']),dtype='float32')
                assert a.shape==(n,DIM)
                np.testing.assert_array_equal(a,x[i,:n]);np.testing.assert_allclose(p[i,:n],row['soft_labels'],atol=1e-7)
                assert mask[i,:n].all() and not mask[i,n:].any()
                signature=hashlib.sha256(json.dumps(dict(v=row['view'],cs=row['candidates']),sort_keys=True).encode()).hexdigest()
                assert signature not in signatures;signatures.add(signature)
                if i in positions:replay_rows[row['seed']]=row
                total+=1
        with gzip.open(ROOT/f'data/execution_debug/{split}.jsonl.gz','rt',encoding='utf-8') as f:
            for line in f:
                d=json.loads(line)
                if d['seed'] not in replay_rows:continue
                row=replay_rows[d['seed']]
                with Environment() as e:
                    v,h=initialize(e,d['scenario']);assert v==row['view'];assert h==d['prior_experiences']
                    assert e.step(row['candidates'][row['selected']])==row['observed_after']
                    assert e.finish()==row['outcome'];assert e.debug()==d['result'];replays+=1
    exp=json.loads((ROOT/'artifacts/experiments.json').read_text())
    with np.load(ROOT/'data/train.npz') as f:assert hashlib.sha256(f['x'].tobytes()).hexdigest()==exp['input_sha256']
    report=dict(v1_files_unchanged=len(baseline),verified_decision_worlds=total,split_overlap=0,
                duplicate_personal_states=0,full_encoder_cache_match=True,exact_replays=replays,
                training_input_fingerprint_matches=True)
    (ROOT/'artifacts/verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(report)


if __name__=='__main__':run()
