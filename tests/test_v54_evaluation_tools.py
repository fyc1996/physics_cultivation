import gzip
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


class Evaluation54Tests(unittest.TestCase):
    def test_wall_limit_is_a_distinct_incomplete_window(self):
        from prototype.npc_policy.policy_v54 import Teacher
        from prototype.shared_world.social_v54 import SocialWorld
        from prototype.shared_world.tools.evaluate_mind_v54 import run_world
        ticks=iter([100.,102.,102.,102.])
        with patch('prototype.shared_world.tools.evaluate_mind_v54.perf_counter',side_effect=lambda:next(ticks,102.)):
            result,_,_,_=run_world(SocialWorld.fixture(count=4,seed=91000),Teacher(),turns=16,days=1,wall_seconds=1)
        self.assertEqual('wall_budget',result['stop'])
        self.assertEqual(0,result['decisions'])
        self.assertEqual(0,result['elapsed_seconds'])

    def test_compact_trace_replays_actual_physical_results(self):
        from prototype.npc_policy.policy_v54 import Teacher
        from prototype.shared_world.social_v54 import SocialWorld
        from prototype.shared_world.tools.evaluate_mind_v54 import run_world,replay_at
        stream=io.StringIO()
        result,_,initial,_=run_world(SocialWorld.fixture(count=4,seed=91000),Teacher(),turns=16,days=1,trace=stream)
        rows=[json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual(16,len(rows))
        self.assertTrue(all('context' not in row and 'mind_after' not in row for row in rows))
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'actual.jsonl.gz'
            with gzip.open(path,'wt',encoding='utf-8') as f:f.write(stream.getvalue())
            self.assertEqual(result['physical'],replay_at(initial,path,result['elapsed_seconds']))


if __name__=='__main__':unittest.main()
