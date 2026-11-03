import json
from pathlib import Path
import tempfile
import unittest

from prototype.npc_policy import dataset
from prototype.npc_policy.recovery import read_checkpoint
from native import NativeWorld
from simulation import Simulation


class SnapshotPartsTests(unittest.TestCase):
    def test_missing_snapshot_part_rejected(self):
        from prototype.npc_policy.snapshot_parts import write_parts,read_parts
        with tempfile.TemporaryDirectory(dir=dataset.ROOT/'prototype/npc_policy/runs') as tmp:
            manifest=write_parts(tmp,{'native':'small','people':[]})
            (Path(tmp)/manifest['parts'][0]['file']).unlink()
            with self.assertRaisesRegex(ValueError,'archive part unreadable'):
                read_parts(tmp,manifest)

    def test_decompressed_part_limit_rejected(self):
        from prototype.npc_policy.snapshot_parts import write_parts,read_parts
        from unittest.mock import patch
        with tempfile.TemporaryDirectory(dir=dataset.ROOT/'prototype/npc_policy/runs') as tmp:
            manifest=write_parts(tmp,{'notes':'x'*128})
            manifest['parts'][0]['bytes']=16
            with patch('prototype.npc_policy.snapshot_parts.PART_BYTES',64):
                with self.assertRaisesRegex(ValueError,'archive part digest/size'):
                    read_parts(tmp,manifest)

    def test_total_decoded_limit_rejected(self):
        from prototype.npc_policy.snapshot_parts import write_parts,read_parts
        from unittest.mock import patch
        with tempfile.TemporaryDirectory(dir=dataset.ROOT/'prototype/npc_policy/runs') as tmp:
            manifest=write_parts(tmp,{'first':'x'*32,'second':'y'*32})
            with patch('prototype.npc_policy.snapshot_parts.TOTAL_BYTES',48):
                with self.assertRaisesRegex(ValueError,'archive total budget'):
                    read_parts(tmp,manifest)

    def test_bounded_parts_restore_all_state_and_detect_tampering(self):
        from prototype.npc_policy.snapshot_parts import write_parts,read_parts
        with tempfile.TemporaryDirectory(dir=dataset.ROOT/'prototype/npc_policy/runs') as tmp:
            w=NativeWorld(4,7,1);self.addCleanup(w.close)
            sim=Simulation(w,None,seed=17)
            # Distinct valid scalar metadata spans several chunks, not discarded history.
            sim.decision_log=[{'actor':i%4,'id':str(i),'notes':'x'*200} for i in range(170)]
            data=sim.snapshot_data(include_diagnostics=False)
            manifest=write_parts(tmp,data,part_bytes=8192)
            self.assertGreater(len(manifest['parts']),8)
            restored=read_parts(tmp,manifest)
            self.assertEqual(json.loads(json.dumps(data)),restored)
            other=NativeWorld(2,1,1);self.addCleanup(other.close)
            loaded=Simulation(other,None);loaded.load_data(restored)
            self.assertEqual(sim.people,loaded.people)
            self.assertEqual(sim.decision_log,loaded.decision_log)
            self.assertEqual(w.dump(),other.dump())
            self.assertEqual(sim.rng.getstate(),loaded.rng.getstate())
            first=Path(tmp)/manifest['parts'][0]['file']
            first.write_bytes(first.read_bytes()[:-3])
            with self.assertRaisesRegex(ValueError,'archive part'):read_parts(tmp,manifest)

    def test_new_checkpoint_uses_parts_and_failed_readback_keeps_old_pointer(self):
        from prototype.npc_policy.recovery import write_checkpoint
        from unittest.mock import patch
        with tempfile.TemporaryDirectory(dir=dataset.ROOT/'prototype/npc_policy/runs') as tmp:
            w=NativeWorld(4,7,1);self.addCleanup(w.close)
            sim=Simulation(w,None)
            args=({}, {}, {'decisions':0,'traces':0,'calls':0},0,{}, {},'test')
            write_checkpoint(tmp,sim,*args)
            meta,data=read_checkpoint(tmp)
            self.assertEqual(meta['snapshot_format'],'parts/0.1')
            self.assertIsInstance(data,dict)
            pointer=Path(tmp,'checkpoint.latest.json').read_bytes()
            with patch('prototype.npc_policy.snapshot_parts.read_parts',side_effect=ValueError('archive part damaged')):
                with self.assertRaises(ValueError):write_checkpoint(tmp,sim,*args)
            self.assertEqual(Path(tmp,'checkpoint.latest.json').read_bytes(),pointer)

    def test_archive_bounds_paths_and_missing_parts_rejected(self):
        from prototype.npc_policy.snapshot_parts import write_parts,read_parts
        with tempfile.TemporaryDirectory(dir=dataset.ROOT/'prototype/npc_policy/runs') as tmp:
            data={'native':'test','people':[],'decisions':[],'traces':[], 'fact_pages':{},'schema':'test'}
            manifest=write_parts(tmp,data,part_bytes=512)
            manifest['parts'][0]['file']='../outside.gz'
            with self.assertRaisesRegex(ValueError,'archive part'):read_parts(tmp,manifest)
            with self.assertRaisesRegex(ValueError,'archive total'):write_parts(tmp,data,total_bytes=1)


if __name__=='__main__':unittest.main()
