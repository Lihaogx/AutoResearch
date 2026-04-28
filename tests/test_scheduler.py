from pathlib import Path

from autoresearch.db import Store
from autoresearch.models import Agent, Project, Task
from autoresearch.scheduler import scheduler_tick


def test_scheduler_tick_writes_status(tmp_path: Path):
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
        "STOP task:task_1\nSTOP agent:agent_1\nPAUSE project\nRESUME project\n",
        encoding="utf-8",
    )
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    project = Project(id="proj_1", name="Paper", path=str(project_dir))
    store.upsert_project(project)
    store.upsert_task(Task(id="task_1", project_id="proj_1", type="summary", title="Summarize status"))
    store.upsert_agent(Agent(id="agent_1", runner="codex", status="running", project_id="proj_1"), ["summary"])

    scheduler_tick(store)

    assert store.get_project("proj_1").status == "active"
    assert store.get_task("task_1").status == "cancelled"
    assert store.get_agent("agent_1").status == "stopped"


def test_scheduler_tick_scopes_stop_commands_to_project(tmp_path: Path):
    project_a = tmp_path / "a"
    project_b = tmp_path / "b"
    (project_a / ".autoresearch").mkdir(parents=True)
    (project_b / ".autoresearch").mkdir(parents=True)
    (project_a / ".autoresearch" / "inbox.md").write_text(
        "STOP task:task_b\nSTOP agent:agent_b\n",
        encoding="utf-8",
    )
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    store.upsert_project(Project(id="proj_a", name="A", path=str(project_a)))
    store.upsert_project(Project(id="proj_b", name="B", path=str(project_b)))
    store.upsert_task(Task(id="task_b", project_id="proj_b", type="summary", title="Summarize B"))
    store.upsert_agent(Agent(id="agent_b", runner="codex", status="running", project_id="proj_b"), ["summary"])

    scheduler_tick(store)

    assert store.get_task("task_b").status == "new"
    assert store.get_agent("agent_b").status == "running"
