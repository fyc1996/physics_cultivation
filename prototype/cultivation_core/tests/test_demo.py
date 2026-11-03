from pathlib import Path
import subprocess
import tempfile
import unittest

BUILD = Path(__file__).resolve().parents[1] / 'build'
EXE = BUILD / 'cultivation_demo.exe'


class DemoTests(unittest.TestCase):
    def invoke(self, args, commands=''):
        self.assertTrue(EXE.exists(), 'development demo has not been implemented/built')
        root = BUILD / 'cli_tests'
        root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as folder:
            return subprocess.run([str(EXE), *args], input=commands, cwd=folder,
                                  encoding='utf8', capture_output=True, timeout=20)

    def test_scripted_resume_cancel_complete(self):
        result = self.invoke(['--scripted'])
        self.assertEqual(0, result.returncode, result.stderr)
        for value in ['SCRIPTED: PASS', 'Resume-equivalent: yes', 'Progress: 10000',
                      'Stage: realm.qi.layer_01', 'No automatic promotion: yes']:
            self.assertIn(value, result.stdout)

    def test_interactive_exit_does_not_finish_or_save(self):
        result = self.invoke(['--interactive'], '1\n0\n')
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn('W DEBUG', result.stdout)
        self.assertIn('Progress: 0', result.stdout)
        self.assertIn('Active: yes', result.stdout)


if __name__ == '__main__':
    unittest.main()
