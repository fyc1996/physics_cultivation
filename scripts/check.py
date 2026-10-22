"""Run the same dependency-free checks locally and in CI, from any directory."""
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    validation = subprocess.run([sys.executable, "-m", "backend.data_loader"], cwd=ROOT)
    if validation.returncode:
        return validation.returncode
    catalog_check = subprocess.run([sys.executable, "-m", "content_catalog", "check"], cwd=ROOT)
    if catalog_check.returncode:
        return catalog_check.returncode
    project_check = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_project.py")], cwd=ROOT)
    if project_check.returncode:
        return project_check.returncode
    sys.path.insert(0, str(ROOT))
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
    if suite.countTestCases() == 0:
        print("ERROR: no tests discovered", file=sys.stderr)
        return 1
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
