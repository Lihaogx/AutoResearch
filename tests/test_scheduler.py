from pathlib import Path

from autoresearch.db import Store
from autoresearch.models import Agent, Project, Task
from autoresearch.scheduler import scheduler_tick


def test_scheduler_tick_assigns_new_task_and_writes_status(tmp_path: Path):
    project_dir = tmp_path / "paper"
    mirror = project_dir / ".autoresearch"
    (mirror / "tasks").mkdir(parents=True)
    (mirror / "memory").mkdir(parents=True)
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    project = Project(id="proj_1", name="Paper", path=str(project_dir))
    store.upsert_project(project)
    store.upsert_task(Task(id="task_1", project_id="proj_1", type="summary", title="Summarize status"))

    scheduler_tick(store)

    assert (mirror / "status.md").exists()
    assert "task_1" in (mirror / "status.md").read_text(encoding="utf-8")


def test_scheduler_tick_handles_project_inbox_control_commands(tmp_path: Path):
    project_dir = tmp_path / "paper"
    mirror = project_dir / ".autoresearch"
    mirror.mkdir(parents=True)
    (mirror / "inbox.md").write_text(
        "STOP task:task_1\nSTOP agent:agent_1\nPAUSE project\n",
        encoding="utf-8",
    )
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    project = Project(id="proj_1", name="Paper", path=str(project_dir))
    store.upsert_project(project)
    store.upsert_task(Task(id="task_1", project_id="proj_1", type="summary", title="Summarize status"))
    store.upsert_agent(Agent(id="agent_1", runner="codex", status="running", project_id="proj_1"), ["summary"])

    scheduler_tick(store)

    assert store.get_project("proj_1").status == "paused"
    assert store.get_task("task_1").status == "cancelled"
    assert store.get_agent("agent_1").status == "stopped"
