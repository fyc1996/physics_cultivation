"""Actual round-trip observations must survive matched-time evaluation replay."""
import gzip
import json
from pathlib import Path
import tempfile
import unittest

from prototype.shared_world.tools import evaluate_mind_v55 as e


class PersonalReplayTests(unittest.TestCase):
    def test_completed_round_trip_keeps_personally_observed_intermediate_place(self):
        runtime, _ = e.course.initial(97000, 'natural', count=2)
        initial = runtime.checkpoint()
        before = e.course.personal_endviews(runtime)
        rows = []
        for number, place in enumerate(('fields', 'valley')):
            actor = 'actor.0'
            runtime.minds[actor].observe(runtime.context(actor))
            at = runtime.world.state['now']
            action = dict(verb='travel', terms=dict(place=place))
            receipt = runtime.world.command('replay.visit.'+str(number), actor, action['verb'], **action['terms'])
            self.assertTrue(receipt['accepted'], receipt)
            rows.append(dict(actor=actor, at=at, action=action, receipt=receipt))
            runtime.world.advance(300)
        after = e.course.personal_endviews(runtime)
        actual = e._outcome(initial, before, after)
        self.assertEqual(actual['totals']['goal_progress'], 1.)
        with tempfile.TemporaryDirectory(dir=e.course.ROOT/'logs') as directory:
            trace = Path(directory)/'trace.jsonl.gz'
            with gzip.open(trace, 'wt', encoding='utf-8') as stream:
                for row in rows:
                    stream.write(json.dumps(row)+'\n')
            replay = e.matched_metrics(initial, trace, 600, runtime.scorer)
        self.assertEqual(replay['totals'], actual['totals'])


if __name__ == '__main__':
    unittest.main()
