from pathlib import Path
import tempfile
import unittest

from scripts.check_project import check_project, validate_tasks


def row(task_id: str, dependency: str = "无", state: str = "待规格") -> str:
    return f"| {task_id} | Task | {state} | {dependency} | Evidence |"


class ProjectRecordTests(unittest.TestCase):
    def test_valid_dependencies_include_milestone(self):
        self.assertEqual(validate_tasks(row("A-001", "M001") + "\n" + row("A-002", "A-001"), {"M001"}), [])

    def test_duplicate_task_is_rejected(self):
        self.assertTrue(any("duplicate" in error for error in validate_tasks(row("A-001") + "\n" + row("A-001"), set())))

    def test_missing_dependency_is_rejected(self):
        self.assertTrue(any("unknown dependency" in error for error in validate_tasks(row("A-001", "A-002"), set())))

    def test_dependency_cycle_is_rejected(self):
        text = row("A-001", "A-002") + "\n" + row("A-002", "A-001")
        self.assertTrue(any("cycle" in error for error in validate_tasks(text, set())))

    def test_unknown_status_is_rejected(self):
        self.assertTrue(any("unknown status" in error for error in validate_tasks(row("A-001", state="Done?"), set())))

    def test_broken_document_link_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "docs").mkdir()
            (root / "PROJECT_LOG.md").write_text("### M001 · record\n## 新记录模板\n", encoding="utf-8")
            (root / "docs/BACKLOG.md").write_text(row("A-001"), encoding="utf-8")
            (root / "AGENTS.md").write_text("", encoding="utf-8")
            (root / "README.md").write_text("[missing](docs/missing.md)\n[external](https://example.com)\n", encoding="utf-8")
            errors = check_project(root)
            self.assertEqual(len(errors), 1)
            self.assertIn("broken local link", errors[0])


if __name__ == "__main__":
    unittest.main()
