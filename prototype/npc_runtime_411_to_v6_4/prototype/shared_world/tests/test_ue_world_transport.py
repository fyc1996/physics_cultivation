"""Wire tests against the existing native DLL and the UE editor client."""
import importlib.util
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Thread

from prototype.shared_world.ue_world_transport import create_server


CLIENT = (Path(__file__).resolve().parents[3] /
          'ue5/我的项目/Content/Python/world_transport_client.py')
spec = importlib.util.spec_from_file_location('world_transport_client', CLIENT)
client_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(client_module)


class WorldTransportTests(unittest.TestCase):
    def setUp(self):
        self.server = create_server(port=0, token='local-test-token', count=4, actor=1)
        self.addCleanup(self.server.server_close)
        thread = Thread(target=self.server.serve_forever, kwargs={'poll_interval': 0.01})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.client = client_module.WorldTransportClient(
            self.server.server_port, 'local-test-token')

    def assert_error(self, status, operation, *args, **kwargs):
        with self.assertRaises(client_module.TransportError) as failure:
            operation(*args, **kwargs)
        self.assertEqual(status, failure.exception.status)

    def test_player_state_uses_native_personal_projection(self):
        view = self.client.read_state()['state']
        self.assertEqual('personal-view/0.2', view['schema'])
        self.assertEqual('npc-1', view['self']['entity_id'])
        self.assertNotIn('actors', view)
        self.assertNotIn('checkpoint', view)

    def test_native_receipts_are_idempotent_and_preserve_rejections(self):
        epoch = self.client.read_state()['epoch']
        first = self.client.action(epoch, 'wait-1', 'wait', quantity=3600)
        replay = self.client.action(epoch, 'wait-1', 'wait', quantity=3600)
        self.assertEqual(dict(accepted=True, reason='', reference=-1), first['receipt'])
        self.assertEqual(first, replay)
        clash = self.client.action(epoch, 'wait-1', 'wait', quantity=7200)
        self.assertEqual('command_id_reused', clash['receipt']['reason'])
        self.assertEqual(1, len(clash['state']['ongoing']))
        rejected = self.client.action(epoch, 'wait-while-busy', 'wait', quantity=3600)
        self.assertFalse(rejected['receipt']['accepted'])
        self.assertEqual('actor_busy', rejected['receipt']['reason'])

    def test_competing_steps_from_same_timestamp_advance_only_once(self):
        start = self.client.read_state()
        checkpoint = start['state']['at']

        def step():
            try:
                return self.client.step(start['epoch'], checkpoint, 60)['state']['at']
            except client_module.TransportError as error:
                return error.status

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual([checkpoint + 60, 409], pool.map(lambda _: step(), range(2)))
        self.assertEqual(checkpoint + 60, self.client.read_state()['state']['at'])

    def test_load_restores_in_flight_work_and_invalidates_previous_epoch(self):
        start = self.client.read_state()
        epoch = start['epoch']
        waiting = self.client.action(epoch, 'wait-2', 'wait', quantity=3600)['state']
        saved = self.client.save()['checkpoint']
        completed = self.client.step(epoch, waiting['at'], 3600)['state']
        self.assertFalse(completed['self']['busy'])
        restored = self.client.load(epoch, saved)
        self.assertNotEqual(epoch, restored['epoch'])
        self.assertEqual(waiting, restored['state'])
        self.assert_error(409, self.client.action, epoch, 'late', 'cancel')
        replay = self.client.action(restored['epoch'], 'wait-2', 'wait', quantity=3600)
        self.assertTrue(replay['receipt']['accepted'])
        self.assertEqual(waiting, replay['state'])
        self.assertEqual(completed,
                         self.client.step(restored['epoch'], waiting['at'], 3600)['state'])

    def test_failed_load_and_bad_action_leave_session_unchanged(self):
        before = self.client.read_state()
        epoch = before['epoch']
        self.assert_error(400, self.client.load, epoch, 'invalid')
        self.assert_error(400, self.client.action, epoch, 'bad', 'wait', quantity=True)
        self.assert_error(400, self.client.request, '/api/action',
                          dict(epoch=epoch, cid='wrong-actor', verb='wait', actor=0))
        self.assertEqual(before, self.client.read_state())

    def test_token_is_required_to_read_or_mutate(self):
        wrong = client_module.WorldTransportClient(self.server.server_port, 'wrong')
        self.assert_error(403, wrong.read_state)
        self.assert_error(403, wrong.save)
        self.assert_error(403, wrong.action, 'anything', 'bad', 'cancel')


if __name__ == '__main__':
    unittest.main()
