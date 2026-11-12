import tempfile
import unittest
from pathlib import Path

from prototype.shared_world.tools import evaluate_long500_v64 as long500

WORK = Path(__file__).resolve().parents[3]

class CheckpointTests(unittest.TestCase):
    def test_atomic_replacement_preserves_progress_on_disk_limit(self):
        with tempfile.TemporaryDirectory(dir=WORK) as directory:
            path = Path(directory) / long500.CHECKPOINT
            summary = {'now': 8, 'decisions': 500}
            state = {'runtime': ['complete state']}
            long500.publish(path, summary, state, budget=4096, reserve=0)
            self.assertEqual(long500.read_checkpoint(path), (summary, state))
            size = path.stat().st_size
            with self.assertRaises(long500.StorageLimit):
                long500.publish(path, {'now': 9}, state, budget=size + 20, reserve=0)
            self.assertEqual(long500.read_checkpoint(path), (summary, state))
            self.assertEqual(list(Path(directory).iterdir()), [path])

    def test_lock_can_be_reacquired_after_exit(self):
        with tempfile.TemporaryDirectory(dir=WORK) as directory:
            path = Path(directory) / 'run.lock'
            with long500.writer_lock(path):
                with self.assertRaisesRegex(RuntimeError, 'writer'):
                    with long500.writer_lock(path):
                        self.fail('acquired the same run twice')
            with long500.writer_lock(path):
                pass

    def test_metrics_retained_across_cuts_and_tail_bounded(self):
        totals = long500.Progress()
        for i in range(100):
            totals.record(dict(actor='actor.0', at=i, action={'verb': 'wait'},
                               goal_id='growth', observed_goal_changes=[]))
        totals.record_events([{'kind': 'Traded', 'sequence': 2, 'at': 100}])
        resumed = long500.Progress(totals.dump())
        resumed.record(dict(actor='actor.1', at=100, action={'verb': 'work'},
                            receipt={'accepted': True}, goal_id='growth',
                            observed_goal_changes=[]))
        self.assertEqual(resumed.dump()['decisions'], 101)
        self.assertEqual(resumed.dump()['decisions_by_actor'], {'actor.0': 100, 'actor.1': 1})
        self.assertEqual(resumed.dump()['events'], {'Traded': 1})
        self.assertEqual(len(resumed.dump()['recent_decisions']), long500.SAMPLE_COUNT)
        self.assertEqual(resumed.dump()['recent_decisions'][-1]['verb'], 'work')
