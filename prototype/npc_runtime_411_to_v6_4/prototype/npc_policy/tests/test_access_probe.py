import unittest,tempfile,json,copy
from pathlib import Path
from unittest.mock import patch
try:
    from prototype.npc_policy import access_behavior_probe as probe
except ImportError:probe=None

class AccessProbeTests(unittest.TestCase):
    def test_probe_starts_from_real_replayed_busy_and_unknown_prefixes(self):
        self.assertIsNotNone(probe,'actual paired behavior probe missing')
        for phase,state in [('expired_quote_still_running','KNOWN_BUSY'),('released_after_refusal','UNKNOWN')]:
            initial=probe.prefix(66111,phase);w=probe.World(initial['world']);v=w.observe('actor.2');c=probe.policy.options(v,initial['preferences'],initial['plan'])
            self.assertTrue(any(probe.policy.access.facts(v,q)['occupancy']==state for q in c if q['action'] and q['action'][0]=='use_access'))
    def test_unselected_model_rejected_before_any_probe_output(self):
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as d:
            root=Path(d);model=root/'64x32-seed519.manifest.json';model.write_text('{}',encoding='utf-8');out=root/'probe'
            row=dict(receipt=None,selected=dict(action=None),policy=dict(source='UNIFIED_NEURAL_POLICY_V4'))
            fake=dict(operations=[dict(op='decision',row=row)],world_sha256='same',plans={},counter=0,final_personal_view=dict(continuation=dict(theory_seconds=0)),actual_model_calls=1,model_inference_seconds=0)
            with patch.object(probe,'prefix',return_value={}),patch.object(probe,'simulate',side_effect=lambda *a:copy.deepcopy(fake)),patch.object(probe,'Scorer'),patch.object(probe,'OldScorer'),patch.object(probe,'SEEDS',(66111,)):
                with self.assertRaises(ValueError):probe.run(model,out)
            self.assertFalse(out.exists())

if __name__=='__main__':unittest.main()
