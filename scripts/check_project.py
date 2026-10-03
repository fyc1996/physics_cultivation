"""Check persistent task records and local Markdown links without dependencies."""
from __future__ import annotations

from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
TASK_PATTERN = re.compile(r"^[A-Z]+-\d+$")


def validate_tasks(text: str, milestone_ids: set[str]) -> list[str]:
    errors: list[str] = []
    tasks: dict[str, list[str]] = {}
    states = {"待规格", "可开发", "进行中", "待验证", "已完成", "阻塞"}
    for line in text.splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) < 3 or not TASK_PATTERN.fullmatch(cells[1]):
            continue
        task_id = cells[1]
        if len(cells) != 7:
            errors.append(f"{task_id}: expected five table columns")
            continue
        if task_id in tasks:
            errors.append(f"{task_id}: duplicate task ID")
            continue
        if cells[3] not in states:
            errors.append(f"{task_id}: unknown status {cells[3]}")
        if not cells[2] or not cells[5]:
            errors.append(f"{task_id}: missing title or completion/next-step evidence")
        dependencies = [] if cells[4] == "无" else [part.strip() for part in cells[4].split(",")]
        tasks[task_id] = dependencies
    if not tasks:
        errors.append("No task records found")
    for task_id, dependencies in tasks.items():
        for dependency in dependencies:
            if dependency not in tasks and dependency not in milestone_ids:
                errors.append(f"{task_id}: unknown dependency {dependency}")
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(task_id: str) -> None:
        if task_id in visiting:
            errors.append(f"{task_id}: dependency cycle")
            return
        if task_id in visited:
            return
        visiting.add(task_id)
        for dependency in tasks[task_id]:
            if dependency in tasks:
                visit(dependency)
        visiting.remove(task_id)
        visited.add(task_id)

    for task_id in tasks:
        visit(task_id)
    return errors


def check_project(root: Path) -> list[str]:
    errors: list[str] = []
    log = (root / "PROJECT_LOG.md").read_text(encoding="utf-8")
    milestone_ids = re.findall(r"^### (M\d+)\s", log, re.MULTILINE)
    if len(milestone_ids) != len(set(milestone_ids)):
        errors.append("PROJECT_LOG.md: duplicate milestone IDs")
    if log.count("## 新记录模板") != 1:
        errors.append("PROJECT_LOG.md: expected exactly one record template")
    errors.extend(validate_tasks((root / "docs/BACKLOG.md").read_text(encoding="utf-8"), set(milestone_ids)))
    documents = [root / "AGENTS.md", root / "README.md", root / "PROJECT_LOG.md"]
    documents.extend((root / "docs").rglob("*.md"))
    for document in documents:
        text = document.read_text(encoding="utf-8")
        # Code examples are illustrative, not required artifact links.
        prose = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
        for target in re.findall(r"\[[^\]\n]+\]\(([^)]+)\)", prose):
            target = target.strip().strip("<>")
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target) or target.startswith("#"):
                continue
            target = target.split("#", 1)[0]
            if target and not (document.parent / target).exists():
                errors.append(f"{document.relative_to(root)}: broken local link {target}")
    return errors


def main() -> int:
    try:
        errors = check_project(ROOT)
    except (OSError, UnicodeError) as exc:
        errors = [str(exc)]
    if errors:
        for error in errors:
            print(f"Project record error: {error}", file=sys.stderr)
        return 1
    print("Project task records and Markdown links passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
