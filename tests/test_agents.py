from pathlib import Path

from autoresearch.agents import assign_task, register_agent
from autoresearch.db import Store
from autoresearch.models import Project, Task


def test_assign_task_matches_capability(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    store.upsert_project(Project(id="proj_1", name="Example", path=str(tmp_path / "p")))
    register_agent(store, "code_agent", "codex", ["coding", "experiment"], project_id="proj_1")
    store.upsert_task(Task(id="task_1", project_id="proj_1", type="coding", title="Fix bug"))

    assignment = assign_task(store, "task_1")

    assert assignment.agent_id == "code_agent"
    assert store.get_task("task_1").status == "running"
    assert store.get_agent("code_agent").status == "running"


def test_assign_task_binds_global_agent_to_project(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    store.upsert_project(Project(id="proj_1", name="Example", path=str(tmp_path / "p")))
    register_agent(store, "global_agent", "codex", ["coding"])
    store.upsert_task(Task(id="task_1", project_id="proj_1", type="coding", title="Fix bug"))

    assignment = assign_task(store, "task_1")

    assert assignment.agent_id == "global_agent"
    assigned = store.get_agent("global_agent")
    assert assigned.status == "running"
    assert assigned.project_id == "proj_1"
