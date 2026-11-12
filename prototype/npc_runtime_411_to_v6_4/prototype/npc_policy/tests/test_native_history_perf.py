"""Equivalence tests for the isolated history-copy optimization DLL."""
import random
import subprocess
from pathlib import Path
import unittest

from prototype.npc_policy.dataset import ROOT
from native import NativeWorld


class NativeHistoryTests(unittest.TestCase):
    def test_allocation_failure_preserves_world_and_receipts(self):
        exe=ROOT/'prototype/shared_world/build_fast/fault_test.exe'
        self.assertTrue(exe.exists(),'run test_fast_faults.ps1 to build native fault harness')
        result=subprocess.run([str(exe)],capture_output=True,text=True,timeout=60)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('allocation failures=128',result.stdout)

    def test_fast_transactions_match_reference_and_keep_all_history(self):
        fast=ROOT/'prototype/shared_world/build_fast/shared_world.dll'
        self.assertTrue(fast.exists(),'isolated optimized native core not built')
        a=NativeWorld(32,53,4,dll_path=ROOT/'prototype/npc_policy/runs/repair-native-reference/shared_world.dll')
        b=NativeWorld(32,53,4,dll_path=fast)
        self.addCleanup(a.close);self.addCleanup(b.close)
        rng=random.Random(71);state=a.state()
        for i in range(3000):
            actor=rng.randrange(32);verb=rng.choice(('cultivate','process','gather','sell','teach','commission','accept','decline','cancel','continue','wait'))
            kw={'verb':verb}
            if verb=='gather':kw.update(item=rng.randrange(3),quantity=rng.choice((1,100,500)))
            if verb=='sell':kw.update(item=rng.randrange(4),quantity=rng.choice((1,100,200)),price=rng.randrange(1,5))
            if verb in ('teach','commission'):kw.update(price=rng.randrange(1,5))
            if verb in ('accept','decline'):kw.update(target=rng.choice(state['offers'])['id'] if state['offers'] else 999)
            if verb=='wait':kw.update(quantity=3600*rng.randrange(1,4))
            left=a.command(f'parity-{i}',actor,**kw);right=b.command(f'parity-{i}',actor,**kw)
            self.assertEqual(left,right)
            if i%31==0:
                self.assertEqual(a.command(f'parity-{i}',actor,**kw),b.command(f'parity-{i}',actor,**kw))
                self.assertEqual(a.command(f'parity-{i}',actor,verb='wait',quantity=99),b.command(f'parity-{i}',actor,verb='wait',quantity=99))
            if i%7==0:a.advance(3600);b.advance(3600)
            if i%100==0:
                state=a.state();self.assertEqual(state,b.state())
                self.assertEqual(a.dump(),b.dump())
        self.assertEqual(a.state(),b.state());self.assertEqual(a.dump(),b.dump())

    def test_restore_rechecks_old_history_and_is_atomic(self):
        fast=ROOT/'prototype/shared_world/build_fast/shared_world.dll'
        self.assertTrue(fast.exists(),'isolated optimized native core not built')
        w=NativeWorld(4,7,1,dll_path=fast);self.addCleanup(w.close)
        self.assertTrue(w.command('inputs',0,'process')['accepted']);w.advance(3600)
        good=w.dump();before=w.state()
        damaged=good.replace('"InputsCommitted"','"Rejected"',1)
        self.assertNotEqual(good,damaged)
        with self.assertRaises(ValueError):w.restore(damaged)
        self.assertEqual(w.state(),before)
        w.restore(good);self.assertEqual(w.state(),before)


if __name__=='__main__':unittest.main()
