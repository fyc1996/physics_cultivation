"""Validate the maintained content catalog, project records and remaining tests."""
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]

def main() -> int:
    for command in ([sys.executable, "-m", "content_catalog", "check"],
                    [sys.executable, str(ROOT / "scripts" / "check_project.py")]):
        result = subprocess.run(command, cwd=ROOT)
        if result.returncode:
            return result.returncode
    sys.path.insert(0, str(ROOT))
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
    if suite.countTestCases() == 0:
        print("ERROR: no tests discovered", file=sys.stderr)
        return 1
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1

if __name__ == "__main__":
    raise SystemExit(main())
