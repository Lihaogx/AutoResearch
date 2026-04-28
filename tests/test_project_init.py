from pathlib import Path

import pytest

from autoresearch.db import Store
from autoresearch.project import init_project, project_id_for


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


def test_init_project_rejects_conflicting_existing_name(tmp_path: Path):
    project_dir = tmp_path / "paper"
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    first = init_project(project_dir, "First", store)

    with pytest.raises(ValueError, match="already initialized"):
        init_project(project_dir, "Second", store)

    assert store.get_project(first.id) == first


def test_init_project_rejects_conflicting_required_file_path(tmp_path: Path):
    project_dir = tmp_path / "paper"
    project_yaml = project_dir / ".autoresearch" / "project.yaml"
    project_yaml.mkdir(parents=True)
    store = Store(tmp_path / "control.sqlite")
    store.initialize()

    with pytest.raises(FileExistsError, match="project.yaml"):
        init_project(project_dir, "Paper", store)

    assert store.get_project(project_id_for(project_dir)) is None
