from pathlib import Path

from autoresearch.db import Store
from autoresearch.models import Project
from autoresearch.tasks import create_task


def test_create_task_defaults_to_new(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    project = Project(id="proj_1", name="Example", path=str(tmp_path / "p"))
    store.upsert_project(project)

    task = create_task(store, project.id, "coding", "Fix parser")

    assert task.status == "new"
    assert store.get_task(task.id) == task
