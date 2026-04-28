from pathlib import Path

from autoresearch.db import Store
from autoresearch.models import Project


def test_store_initializes_schema(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()

    tables = store.table_names()
    assert "projects" in tables
    assert "tasks" in tables
    assert "agents" in tables
    assert "approvals" in tables
    assert "events" in tables
    assert "monitors" in tables


def test_register_and_get_project(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()

    project = Project(id="proj_1", name="Example", path="/tmp/example", status="active")
    store.upsert_project(project)

    loaded = store.get_project("proj_1")
    assert loaded == project
