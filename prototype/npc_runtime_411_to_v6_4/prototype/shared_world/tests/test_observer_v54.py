"""Sidecar boundaries; fake runtime keeps these independent of v54 training."""
import copy
import json
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

from prototype.shared_world.observer.play_v54 import Session, create_server, parser


class Scorer:
    identity = 'checkpoint-sha256'
    source = 'EXPLICIT_OBSERVER_TEST_FIXTURE_V54'


class Mind:
    def __init__(self, actor):
        self.state = dict(actor=actor, values={'honesty': 75}, goals=[], obligations=[])

    def dump(self):
        return copy.deepcopy(self.state)


class Runtime:
    """Models the agreed API, including world mutation without yielded rows."""
    def __init__(self, scorer=None):
        self.scorer = scorer or Scorer()
        self.player = 'actor.1'
        self.world = type('World', (), {})()
        self.world.state = dict(now=0, seed=54, actors={
            'actor.0': {'name': '林青', 'alive': True},
            'actor.1': {'name': '玩家', 'alive': True}}, events=[])
        self.minds = {actor: Mind(actor) for actor in self.world.state['actors']}
        self.active = 0
        self.overlap = False

    def context(self, actor):
        self.world.state['actors'][actor]['K'] = {'observed_at': self.world.state['now']}
        return dict(observation=dict(actor=actor, at=self.world.state['now'],
                    self={'name': self.world.state['actors'][actor]['name']},
                    personal_secret=actor), mind=self.minds[actor].dump())

    def iter_run(self, max_decisions, seconds):
        self.active += 1
        self.overlap |= self.active > 1
        try:
            for _ in range(max_decisions):
                time.sleep(.002)
                self.world.state['now'] += seconds
                event = dict(kind='proposed', actor='actor.0', at=self.world.state['now'])
                self.world.state['events'].append(event)
                yield dict(actor='actor.0', at=self.world.state['now'], status='submitted',
                           source=self.scorer.source, decision={'model': self.scorer.identity})
        finally:
            self.active -= 1

    def submit_player(self, verb, **terms):
        receipt = dict(accepted=True, verb=verb, terms=terms)
        self.world.state['events'].append(dict(kind='replied', actor=self.player,
                                              at=self.world.state['now']))
        return receipt

    def checkpoint(self):
        return copy.deepcopy(dict(schema='mind-runtime/0.5.4', world=self.world.state,
                                  minds={a: m.dump() for a, m in self.minds.items()}, player=self.player))

    @classmethod
    def restore(cls, saved, scorer):
        if saved.get('schema') != 'mind-runtime/0.5.4':
            raise ValueError('runtime schema')
        result = cls(scorer)
        result.world.state = copy.deepcopy(saved['world'])
        result.player = saved['player']
        result.minds = {actor: Mind(actor) for actor in saved['minds']}
        for actor, state in saved['minds'].items():
            result.minds[actor].state = copy.deepcopy(state)
        return result


def options(context, mind):
    assert context['observation']['actor'] == 'actor.1', 'player choices must be personal'
    return ([dict(key='reply', goal='合作', objective='social', route='respond', target='actor.0',
                  action=dict(verb='respond', terms={'to': 'actor.0', 'decision': 'accept'}))], {'source': 'personal'})


class SidecarTests(unittest.TestCase):
    def test_long_real_history_keeps_choices_and_fits_restorable_download(self):
        from prototype.shared_world.social_v54 import SocialWorld
        from prototype.shared_world.mind_runtime_v54 import MindRuntime
        from prototype.npc_policy.policy_v54 import Teacher
        from prototype.shared_world.observer.play_v54 import MAX_BODY
        scorer=Teacher();scorer.identity='explicit-long-history-test-teacher'
        session=Session(MindRuntime(SocialWorld.fixture(count=8,seed=54008,practice_source=True),scorer,player='actor.7'))
        session.step(64,86400);session.step(64,86400)
        saved=session.checkpoint()
        self.assertLess(len(json.dumps(dict(checkpoint=saved),ensure_ascii=False).encode('utf-8'))+1024,MAX_BODY)
        neural=[r for r in session.rows if r.get('mind_decision')]
        self.assertGreater(len(neural),64)
        for row in neural:
            decision=row['mind_decision'];self.assertNotIn('trace',decision)
            chosen=[c for c in decision['scored_choices'] if c['chosen']]
            self.assertEqual(1,len(chosen));self.assertEqual(row['action'],chosen[0]['action'])
            self.assertEqual(decision['candidate_count'],len(decision['scored_choices'])+decision['omitted_candidates'])
        session.step(1,3600);expected=session.checkpoint()
        session.load_checkpoint(saved);self.assertEqual(saved,session.checkpoint())
        session.step(1,3600)
        # Performance timings are not a reproducible world fact.
        def strip(value):
            if isinstance(value,dict):return {k:strip(v) for k,v in value.items() if k not in ('profile_ms','model_ms')}
            if isinstance(value,list):return [strip(v) for v in value]
            return value
        self.assertEqual(strip(expected),strip(session.checkpoint()))

    def session(self):
        return Session(Runtime(), options_fn=options, manifest='trained.manifest.json')

    def test_checkpoint_freezes_world_minds_rows_and_replays_same_continuation(self):
        session = self.session()
        session.step(2, 60)
        saved = session.checkpoint()
        session.step(1, 60)
        expected = session.checkpoint()
        self.assertEqual(2, len(saved['rows']))
        session.load_checkpoint(saved)
        self.assertEqual(saved, session.checkpoint())
        session.step(1, 60)
        self.assertEqual(expected, session.checkpoint())

    def test_bad_model_schema_rows_or_mind_does_not_replace_session(self):
        session = self.session()
        session.step(1, 10)
        before = session.checkpoint()
        for mutate in [lambda d: d['model'].update(identity='other'),
                       lambda d: d['model'].update(source='teacher'),
                       lambda d: d.update(schema='old-session'),
                       lambda d: d['runtime'].update(schema='old-runtime'),
                       lambda d: d['rows'][0].update(actor='ghost'),
                       lambda d: d['rows'][0].update(at=999999),
                       lambda d: d['runtime']['minds'].clear()]:
            broken = copy.deepcopy(before)
            mutate(broken)
            with self.assertRaises((ValueError, KeyError)):
                session.load_checkpoint(broken)
            self.assertEqual(before, session.checkpoint())

    def test_structured_choices_revalidate_revision_and_reject_raw_commands(self):
        session = self.session()
        view = session.view('actor.0')
        self.assertEqual('actor.0', view['selected']['observation']['personal_secret'])
        self.assertEqual('reply', view['player']['options'][0]['key'])
        row = session.act('reply', view['revision'])
        self.assertEqual('player', row['source'])
        self.assertTrue(row['receipt']['accepted'])
        for key, revision in [('reply', view['revision']), ('invented', session.revision)]:
            with self.assertRaises(ValueError):
                session.act(key, revision)
        self.assertEqual(1, len(session.rows))

    def test_observer_reads_do_not_change_runtime_knowledge_or_saved_boundary(self):
        session = self.session()
        before = session.checkpoint()
        session.view('actor.0')
        session.view('actor.1')
        self.assertEqual(before, session.checkpoint())

    def test_policy_duplicate_keys_for_same_action_are_collapsed(self):
        session = self.session()
        choice = options(session.runtime.context('actor.1'), session.runtime.minds['actor.1'])[0][0]
        duplicate = dict(choice, objective='another-objective')
        session.options_fn = lambda *_: ([choice, duplicate], {})
        self.assertEqual(1, len(session.view()['player']['options']))
        duplicate = dict(choice, action={'verb': 'other', 'terms': {}})
        with self.assertRaises(ValueError):
            session.view()

    def test_real_v54_runtime_personal_choices_and_roundtrip(self):
        from prototype.shared_world.social_v54 import SocialWorld
        from prototype.shared_world.mind_runtime_v54 import MindRuntime
        from prototype.npc_policy.policy_v54 import Teacher
        scorer = Teacher()
        scorer.identity = 'explicit-test-teacher-not-trained-model'
        session = Session(MindRuntime(SocialWorld.fixture(count=8, seed=54008,
                          practice_source=True, redistribute=True), scorer, player='actor.7'))
        before = session.checkpoint()
        view = session.view('actor.0')
        self.assertEqual(before, session.checkpoint())
        self.assertGreater(len(view['player']['options']), 0)
        self.assertIn('interactions', view['selected']['observation'])
        key = next(c['key'] for c in view['player']['options'] if c['action']['verb'] == 'inquire')
        row = session.act(key, view['revision'])
        self.assertTrue(row['receipt']['accepted'])
        session.step(2, 3600)
        saved = session.checkpoint()
        session.load_checkpoint(saved)
        self.assertEqual(saved, session.checkpoint())

    def test_steps_are_bounded_and_serialized(self):
        session = self.session()
        for count, seconds in [(0, 1), (65, 1), (True, 1), (1, 0), (1, 86402)]:
            with self.assertRaises(ValueError):
                session.step(count, seconds)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda _: session.step(2, 1), range(8)))
        self.assertFalse(session.runtime.overlap)
        self.assertEqual(16, len(session.rows))

    def test_rowless_advance_invalidates_choices_and_records_world_events(self):
        session = self.session()
        def advance(*_):
            session.runtime.world.state['now'] += 30
            session.runtime.world.state['events'].append(dict(kind='completed', at=30, actor='actor.0'))
            return iter(())
        session.runtime.iter_run = advance
        revision = session.revision
        session.step(1, 30)
        self.assertGreater(session.revision, revision)
        self.assertEqual('completed', session.view()['events'][-1]['kind'])

    def test_cli_accepts_requested_count_spelling(self):
        args = parser().parse_args(['--manifest', 'v54.json', '--port', '6764', '--seed', '52', '--count8'])
        self.assertEqual((args.count, args.port, args.seed), (8, 6764, 52))
        self.assertEqual('v54.json', str(parser().parse_args(['--model', 'v54.json']).manifest))

    def test_http_static_state_actions_and_save_load(self):
        session = self.session()
        server = create_server(session, port=0)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        origin = f'http://127.0.0.1:{server.server_port}'
        def request(path, data=None, request_origin=origin):
            headers = {'Content-Type': 'application/json', 'Origin': request_origin}
            req = Request(origin + path, data=None if data is None else json.dumps(data).encode(), headers=headers)
            with urlopen(req, timeout=3) as reply:
                return reply.read()
        try:
            self.assertIn(b'mind54.js', request('/'))
            self.assertIn(b'init', request('/mind54.js'))
            view = json.loads(request('/api/state?actor=actor.0'))
            self.assertEqual('actor.0', view['selected']['id'])
            action = json.loads(request('/api/action', {'key': 'reply', 'revision': view['revision']}))
            self.assertTrue(action['state']['rows'][-1]['receipt']['accepted'])
            for path, data, status in [('/api/action', {'verb': 'cheat', 'terms': {}}, 400),
                                       ('/api/step', {'count': 10000}, 400),
                                       ('/api/load', {'checkpoint': {}}, 400)]:
                with self.assertRaises(HTTPError) as caught:
                    request(path, data)
                self.assertEqual(status, caught.exception.code)
            with self.assertRaises(HTTPError) as caught:
                request('/api/step', {}, 'http://outside.invalid')
            self.assertEqual(403, caught.exception.code)
            stepped = json.loads(request('/api/step', {'count': 1, 'seconds': 60}))
            self.assertEqual(2, stepped['state']['row_count'])
            saved = json.loads(request('/api/save', {}))['checkpoint']
            with patch('prototype.shared_world.observer.play_v54.MAX_BODY', 256):
                with self.assertRaises(HTTPError) as caught:
                    request('/api/save', {})
                self.assertEqual(413, caught.exception.code)
            request('/api/step', {})
            restored = json.loads(request('/api/load', {'checkpoint': saved}))
            self.assertEqual(2, restored['state']['row_count'])
            self.assertEqual(saved, session.checkpoint())
        finally:
            server.shutdown()
            server.server_close()
            worker.join(2)


if __name__ == '__main__':
    unittest.main()
