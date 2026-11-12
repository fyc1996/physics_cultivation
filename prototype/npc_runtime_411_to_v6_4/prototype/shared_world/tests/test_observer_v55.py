"""Independent observer tests; no listening server is started by this suite."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import unittest

from prototype.shared_world.tests.test_runtime_v55 import initial, strip_timings


class Observer55Tests(unittest.TestCase):
    def session(self):
        from prototype.shared_world.observer.play_v55 import Session
        return Session(initial(player='actor.3'), manifest='explicit-test-only.json')

    def test_view_has_goals_society_and_personal_player_options_without_mutating_k(self):
        session = self.session(); before = session.checkpoint()
        view = session.view('actor.0')
        self.assertEqual('mind55-observer/1', view['schema'])
        self.assertIn('society', view['selected']['observation'])
        self.assertIn('personal_goals', view['selected']['mind'])
        self.assertEqual('actor.3', view['player']['id'])
        self.assertTrue(view['developer_view'])
        self.assertEqual(before, session.checkpoint())

    def test_save_load_dynamic_restore_replay_and_bound_history(self):
        session = self.session(); session.step(4, 100)
        saved = session.checkpoint(); session.step(2, 100); expected = session.checkpoint()
        session.load_checkpoint(saved)
        self.assertEqual(saved, session.checkpoint())
        session.step(2, 100)
        self.assertEqual(strip_timings(expected), strip_timings(session.checkpoint()))
        row = next(r for r in session.rows if r.get('mind_decision'))
        self.assertIn('goal_id', row)
        self.assertTrue(row['personal_before']['goals'])
        self.assertIn('society', row['personal_before'])
        choices = row['mind_decision']['scored_choices']
        self.assertEqual(1, sum(c['chosen'] for c in choices))
        self.assertEqual(row['action'], next(c['action'] for c in choices if c['chosen']))
        self.assertLess(len(json.dumps(saved).encode()), 16 * 1024 * 1024)

    def test_bad_save_is_atomic_and_stale_actions_rejected(self):
        session = self.session(); before = session.checkpoint()
        for mutate in [lambda s: s.update(schema='mind54-observer/1'),
                       lambda s: s['model'].update(source='wrong'),
                       lambda s: s['runtime'].update(source='wrong')]:
            broken = deepcopy(before); mutate(broken)
            with self.assertRaises(ValueError): session.load_checkpoint(broken)
            self.assertEqual(before, session.checkpoint())
        with self.assertRaises(ValueError): session.act('not-offered', session.revision)
        with self.assertRaises(ValueError): session.act('any', session.revision - 1)

    def test_real_player_travel_receipt_stale_menu_and_midjob_save(self):
        session = self.session()
        view = session.view('actor.3')
        choice = next(c for c in view['player']['options'] if c['action'] ==
                      dict(verb='travel', terms=dict(place='fields')))
        row = session.act(choice['key'], view['revision'])
        self.assertTrue(row['receipt']['accepted'], row)
        with self.assertRaises(ValueError): session.act(choice['key'], view['revision'])
        before = session.checkpoint()
        self.assertTrue(session.runtime.world._busy('actor.3'))
        session.load_checkpoint(before)
        self.assertEqual(before, session.checkpoint())
        session.runtime.world.advance(300)
        self.assertEqual('fields', session.view('actor.3')['selected']['observation']['society']['location'])
        session.runtime.world.validate()

    def test_cli_and_static_are_independent_and_default_to_6766(self):
        from prototype.shared_world.observer.play_v55 import STATIC, parser
        args = parser().parse_args(['--model', 'new-v55.manifest.json'])
        self.assertEqual(6766, args.port)
        directory = Path(__file__).resolve().parents[1] / 'observer'
        for name, _ in STATIC.values():
            self.assertTrue(name.startswith('mind55.'))
            self.assertTrue((directory / name).is_file())
        html = (directory / 'mind55.html').read_text(encoding='utf-8')
        self.assertIn('/mind55.js', html)
        self.assertIn('goal', html)

    def test_renderer_shows_actual_goals_scores_society_and_escapes_records(self):
        node = shutil.which('node')
        if not node: self.skipTest('node unavailable; real browser test remains separate')
        asset = Path(__file__).resolve().parents[1] / 'observer' / 'mind55.js'
        script = """
const assert=require('assert');const ui=require(process.argv[1]);
assert.equal(ui.phase({kind:'SocietyWorkEnded',outcome:'completed'}).label,'完成');
assert.equal(ui.phase({kind:'SocietyResponded',decision:'decline'}).label,'拒绝');
assert.equal(ui.phase({kind:'SocietyWorkEnded',outcome:'cancelled'}).label,'已取消');
const html=ui.detailHTML({mind:{personal_goals:[{id:'g1',desired_state:'<unsafe>',basis:['seen'],completion_evidence:[]}]},observation:{society:{places:[{id:'p1'}],skills:['s1'],projects:[{id:'j1'}]}}});
for (const value of ['g1','&lt;unsafe&gt;','seen','p1','s1','j1']) assert(html.includes(value), value);
assert(!html.includes('<unsafe>'));
const timeline=ui.timelineHTML({rows:[{actor:'a',at:1,goal_id:'g1',receipt:{accepted:false,reason:'busy'},mind_decision:{scored_choices:[{score:1.25,route:'real-route',chosen:true}]}}]});
for (const value of ['g1','1.25','real-route','busy']) assert(timeline.includes(value), value);
const places=ui.placesHTML({places:[{id:'valley',adjacent:['fields']},{id:'fields',adjacent:['valley']}],location:'valley'});
for(const value of ['valley','fields','连接示意','当前位置']) assert(places.includes(value),value);
"""
        result = subprocess.run([node, '-e', script, str(asset)], capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stderr)


if __name__ == '__main__': unittest.main()
