"""Check the Blender entry point without importing Blender in normal Python."""
from pathlib import Path
import unittest


class ProcessorEntryTests(unittest.TestCase):
    def test_processor_is_executable_python(self):
        path = Path(__file__).resolve().parents[1] / 'blender' / 'process_static_asset.py'
        compile(path.read_text(encoding='utf-8'), str(path), 'exec')


if __name__ == '__main__':
    unittest.main()
