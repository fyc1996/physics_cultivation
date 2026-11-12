import unittest

from prototype.shared_world.observer.play import Session
from prototype.shared_world.open_social import OpenWorld


class ObserverPlayTests(unittest.TestCase):
    def test_v52_transaction_and_objective_survive_web_save_load(self):
        from prototype.shared_world.mind_runtime_v52 import MindRuntime
        from prototype.shared_world.open_sandbox import sandbox
        session=Session(sandbox(83120,'scarce'),None,runtime_factory=MindRuntime)
        session.act('ask_stock',dict(to='actor.0'));row=session.step()
        self.assertIn('threads',row['mind_after']);self.assertIn('objective',row)
        saved=session.checkpoint();session.step();session.load_checkpoint(saved)
        self.assertEqual(saved,session.checkpoint())

    def test_snapshot_history_is_frozen_while_session_continues(self):
        from prototype.shared_world.mind_runtime_v51 import MindRuntime
        from prototype.shared_world.open_sandbox import sandbox
        session=Session(sandbox(79112,'scarce'),None,runtime_factory=MindRuntime)
        session.step();saved=session.checkpoint();session.step()
        self.assertEqual(1,len(saved['rows']))

    def test_v51_agenda_and_evidence_survive_web_save_without_cross_version_load(self):
        from prototype.shared_world.mind_runtime_v51 import MindRuntime
        from prototype.shared_world.mind_runtime import MindRuntime as Older
        from prototype.shared_world.open_sandbox import sandbox
        session=Session(sandbox(79111,'scarce'),None,runtime_factory=MindRuntime)
        session.act('ask_stock',dict(to='actor.0'));row=session.step()
        self.assertIn('goal_events',row['mind_after'])
        saved=session.checkpoint();session.step();session.load_checkpoint(saved)
        self.assertEqual(saved,session.checkpoint())
        previous=Session(sandbox(79111,'scarce'),None,runtime_factory=Older)
        with self.assertRaises(ValueError):session.load_checkpoint(previous.checkpoint())

    def test_individual_mind_questions_reach_recipient_and_save_restores_personality(self):
        from prototype.shared_world.mind_runtime import MindRuntime
        from prototype.shared_world.open_sandbox import sandbox
        session = Session(sandbox(75011, 'scarce'), None, runtime_factory=MindRuntime)
        self.assertIn('ask_stock', session.view()['actions'])
        row = session.act('ask_stock', dict(to='actor.0'))
        self.assertTrue(row['receipt']['accepted'])
        decision = session.step()
        self.assertEqual('actor.0', decision['actor'])
        self.assertTrue(decision['context']['mind']['questions'])
        saved = session.checkpoint()
        session.step()
        session.load_checkpoint(saved)
        self.assertEqual(saved, session.checkpoint())

    def test_save_cannot_switch_decision_architecture(self):
        from prototype.shared_world.mind_runtime import MindRuntime
        from prototype.shared_world.open_sandbox import sandbox
        neural = Session(sandbox(75012, 'scarce'), None, runtime_factory=MindRuntime)
        older = Session(sandbox(75012, 'scarce'), lambda _: None)
        for target, other in ((neural, older), (older, neural)):
            before = target.checkpoint()
            with self.assertRaises(ValueError):
                target.load_checkpoint(other.checkpoint())
            self.assertEqual(before, target.checkpoint())

    def test_player_can_inspect_own_supplies_without_calling_npc_planner(self):
        world = OpenWorld.fixture(count=4, seed=211, rooms=2, practice_source=True)
        session = Session(world, lambda _: self.fail('player action must not call the planner'))
        personal = session.view()
        self.assertIn('read_label', personal['actions'])
        self.assertNotIn('cultivate', personal['actions'])
        row = session.act('read_label', dict(lot=personal['inventory'][0]['id']))
        self.assertTrue(row['receipt']['accepted'])
        self.assertEqual('player', row['source'])
        self.assertNotIn('LabelRead', [event['kind'] for event in row['world_events']])

    def test_spectator_keeps_all_four_actors_and_cannot_inject_actions(self):
        world = OpenWorld.fixture(count=4, seed=211, rooms=2, practice_source=True)
        planner = lambda _: dict(goal='pause', action=dict(verb='wait', terms=dict(seconds=3600)))
        session = Session(world, planner, spectate=True, situational=True, profile='mature')
        self.assertIsNone(session.view()['actor'])
        self.assertEqual(4, session.view()['npc_count'])
        with self.assertRaises(ValueError):
            session.act('say', dict(to='actor.0', text='hello'))
        self.assertEqual(set(world.state['actors']), {session.step()['actor'] for _ in range(4)})
        self.assertTrue(all('situation' in row['context'] for row in session.rows))

    def test_player_action_changes_only_subsequent_recipient_input(self):
        world = OpenWorld.fixture(count=4, seed=211, rooms=2, practice_source=True)
        seen = []

        def planner(context):
            seen.append(context)
            return dict(goal='continue my work', action=dict(verb='wait', terms=dict(seconds=60)))

        session = Session(world, planner)
        self.assertFalse(session.rows)
        player_row = session.act('say', dict(to='actor.0', text='Can we discuss trading?'))
        self.assertEqual('player', player_row['source'])
        self.assertTrue(player_row['receipt']['accepted'])
        self.assertEqual(['OpenMessage'], [event['kind'] for event in player_row['world_events']])
        self.assertFalse(seen)
        decision = session.step()
        self.assertEqual('actor.0', decision['actor'])
        self.assertEqual('Can we discuss trading?', seen[0]['direct_inputs']['recent_messages'][0]['text'])
        self.assertNotEqual(session.player, decision['actor'])
        self.assertFalse(decision['world_events'])

    def test_observe_only_mode_keeps_personal_pursuit_and_real_effects(self):
        world = OpenWorld.fixture(count=4, seed=211, rooms=2, practice_source=True)
        actor = sorted(world.state['actors'])[0]
        session = Session(world, lambda _: dict(goal='check my supplies', action=dict(verb='read_label', terms=dict(lot='focus.0'))),
                          planning=True)
        row = session.step()
        self.assertTrue(session.view()['planning'])
        self.assertIn('pursuit', row)
        self.assertEqual(actor, row['actor'])
        self.assertTrue(row['receipt']['accepted'])
        for _ in range(4):
            session.step()
        events = [event for entry in session.rows for event in entry['world_events']]
        self.assertTrue(any(event['actor'] == actor and event['kind'] == 'LabelRead' for event in events))

    def test_player_proposal_does_not_move_inventory_without_consent(self):
        world = OpenWorld.fixture(count=4, seed=211, rooms=2, practice_source=True)
        session = Session(world, lambda _: self.fail('player action must not call the planner'))
        mine = session.view()['inventory']
        row = session.act('propose', dict(to='actor.0', lot=mine[0]['id'], quantity=1, price=0, ttl=600))
        self.assertTrue(row['receipt']['accepted'])
        self.assertEqual(mine, session.view()['inventory'])
        with self.assertRaises(ValueError):
            session.act('respond', dict(proposal=row['receipt']['reference'], decision='accept'))

