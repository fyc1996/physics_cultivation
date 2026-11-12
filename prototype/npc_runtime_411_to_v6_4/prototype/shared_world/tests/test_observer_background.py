import tempfile
import unittest
from pathlib import Path
from threading import Event
from time import monotonic, sleep

from prototype.shared_world.open_sandbox import sandbox
from prototype.shared_world.observer.play import Session
from prototype.shared_world.observer.play_background import Background


def wait_until(test):
    until = monotonic() + 2
    while not test():
        if monotonic() > until:
            raise AssertionError('background did not reach the expected boundary')
        sleep(0.005)


class ObserverBackgroundTests(unittest.TestCase):
    def test_pause_does_not_wait_on_model_and_save_load_restores_exact_boundary(self):
        entered, release = Event(), Event()

        def planner(context):
            entered.set()
            release.wait(2)
            return dict(goal='look after my supplies', action=dict(verb='read_label', terms=dict(lot='focus.0')))

        with tempfile.TemporaryDirectory(dir=Path.cwd()) as home:
            session = Session(sandbox(2087, 'mixed'), planner)
            runner = Background(session, Path(home) / 'checkpoint.json')
            try:
                runner.start(False)
                self.assertTrue(entered.wait(2))
                self.assertTrue(runner.state()['background']['busy'])
                runner.pause()
                self.assertEqual([], runner.state()['rows'])
                with self.assertRaises(RuntimeError):
                    runner.save()
                release.set()
                wait_until(lambda: not runner.state()['background']['busy'])
                runner.save()
                self.assertEqual(1, len(runner.state()['rows']))
                runner.manual(lambda: session.act('say', dict(to='actor.0', text='test branch')))
                self.assertEqual(2, len(runner.state()['rows']))
                runner.load()
                self.assertEqual(1, len(runner.state()['rows']))
                self.assertEqual(1, runner.state()['background']['revision'])
                self.assertEqual('label-work.1', session.runtime.world.state['information']['jobs']['actor.0']['id'])
            finally:
                release.set()
                runner.close()
