from pathlib import Path

from autoresearch.db import Store
from autoresearch.project import init_project


def test_init_project_creates_mirror_and_registers_project(tmp_path: Path):
    project_dir = tmp_path / "paper"
    db_path = tmp_path / "data" / "control.sqlite"
    store = Store(db_path)
    store.initialize()

    project = init_project(project_dir, "Paper", store)

    root = project_dir / ".autoresearch"
    assert (root / "project.yaml").exists()
    assert (root / "inbox.md").exists()
    assert (root / "status.md").exists()
    assert (root / "memory" / "working_summary.md").exists()
    assert (root / "tasks" / "approvals.jsonl").exists()
    assert store.get_project(project.id) == project
