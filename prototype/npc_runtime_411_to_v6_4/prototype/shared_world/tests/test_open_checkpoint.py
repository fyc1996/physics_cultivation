import json
import unittest

from prototype.shared_world.open_autonomy import OpenRuntime
from prototype.shared_world.open_checkpoint import snapshot, restore
from prototype.shared_world.open_sandbox import sandbox


def planner(context):
    actor = context['actor']
    if actor == 'actor.0' and not context['goal']:
        return dict(goal='cultivate', action=dict(verb='cultivate', terms=dict(seconds=600)))
    return dict(goal='own work', action=dict(verb='wait', terms=dict(seconds=86400)))


class OpenCheckpointTests(unittest.TestCase):
    def test_roundtrip_keeps_inflight_work_and_unread_trigger(self):
        runtime = OpenRuntime(sandbox(2087, 'mixed'), planner, player='actor.3', continuity=True, planning=True)
        runtime.run(1, 100)
        runtime.submit_player('say', to='actor.0', text='Are you available after work?')
        saved = json.loads(json.dumps(snapshot(runtime)))
        branch = restore(saved, planner)
        self.assertEqual(snapshot(runtime), snapshot(branch))
        original, restored = (list(item.iter_run(12, 900)) for item in (runtime, branch))
        for row in original + restored:
            row.pop('model_ms', None)
        self.assertEqual(original, restored)
        self.assertEqual(runtime.world.dump(), branch.world.dump())
        self.assertTrue(any(row.get('stimuli') and row.get('work_before') for row in restored))
        self.assertTrue(any(event['kind'] == 'PreparationEnded' for event in branch.world.state['events']))

    def test_bad_schema_cannot_make_a_runtime(self):
        with self.assertRaises(ValueError):
            restore({'schema': 'not-a-save'}, planner)
