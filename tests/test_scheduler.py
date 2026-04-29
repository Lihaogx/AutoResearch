from pathlib import Path

import pytest

from autoresearch.db import Store
from autoresearch.monitors import create_monitor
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
    assert "task_1" in (mirror / "tasks" / "open.jsonl").read_text(encoding="utf-8")


def test_scheduler_tick_runs_echo_agent_to_success(tmp_path: Path):
    project_dir = tmp_path / "paper"
    (project_dir / ".autoresearch").mkdir(parents=True)
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    store.upsert_project(Project(id="proj_1", name="Paper", path=str(project_dir)))
    store.upsert_task(Task(id="task_1", project_id="proj_1", type="summary", title="Summarize status"))
    store.upsert_agent(Agent(id="agent_1", runner="echo", status="idle", project_id="proj_1"), ["summary"])

    scheduler_tick(store)

    assert store.get_task("task_1").status == "succeeded"
    assert store.get_agent("agent_1").status == "idle"
    assert "task_1" in (project_dir / ".autoresearch" / "agents" / "agent_1" / "outbox.md").read_text(
        encoding="utf-8"
    )
    assert "agent_1 succeeded" in (
        project_dir / ".autoresearch" / "memory" / "working_summary.md"
    ).read_text(encoding="utf-8")
    events = store.list_events(project_id="proj_1")
    assert [event["type"] for event in events] == ["task.assigned", "runner.started", "runner.succeeded"]
    assert events[0]["payload"] == {"runner": "echo"}
    assert events[2]["payload"]["status"] == "succeeded"
    state = project_dir / ".autoresearch" / "agents" / "agent_1" / "state.md"
    assert "- Status: idle" in state.read_text(encoding="utf-8")
    log = project_dir / ".autoresearch" / "agents" / "agent_1" / "log.jsonl"
    assert "task.assigned" in log.read_text(encoding="utf-8")
    assert "runner.succeeded" in log.read_text(encoding="utf-8")


def test_scheduler_tick_executes_one_assignment_per_tick(tmp_path: Path):
    project_dir = tmp_path / "paper"
    (project_dir / ".autoresearch").mkdir(parents=True)
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    store.upsert_project(Project(id="proj_1", name="Paper", path=str(project_dir)))
    store.upsert_task(Task(id="task_1", project_id="proj_1", type="summary", title="First"))
    store.upsert_task(Task(id="task_2", project_id="proj_1", type="summary", title="Second"))
    store.upsert_agent(Agent(id="agent_1", runner="echo", status="idle", project_id="proj_1"), ["summary"])
    store.upsert_agent(Agent(id="agent_2", runner="echo", status="idle", project_id="proj_1"), ["summary"])

    scheduler_tick(store)

    statuses = {task.id: task.status for task in store.list_tasks("proj_1")}
    assert list(statuses.values()).count("succeeded") == 1
    assert list(statuses.values()).count("new") == 1


def test_scheduler_tick_executes_one_assignment_per_tick_across_projects(tmp_path: Path):
    project_a = tmp_path / "a"
    project_b = tmp_path / "b"
    (project_a / ".autoresearch").mkdir(parents=True)
    (project_b / ".autoresearch").mkdir(parents=True)
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    store.upsert_project(Project(id="proj_a", name="A", path=str(project_a)))
    store.upsert_project(Project(id="proj_b", name="B", path=str(project_b)))
    store.upsert_task(Task(id="task_a", project_id="proj_a", type="summary", title="A"))
    store.upsert_task(Task(id="task_b", project_id="proj_b", type="summary", title="B"))
    store.upsert_agent(Agent(id="agent_a", runner="echo", status="idle", project_id="proj_a"), ["summary"])
    store.upsert_agent(Agent(id="agent_b", runner="echo", status="idle", project_id="proj_b"), ["summary"])

    scheduler_tick(store)

    statuses = [store.get_task("task_a").status, store.get_task("task_b").status]
    assert statuses.count("succeeded") == 1
    assert statuses.count("new") == 1


def test_scheduler_tick_blocks_unconfigured_adapter_agent(tmp_path: Path):
    project_dir = tmp_path / "paper"
    (project_dir / ".autoresearch").mkdir(parents=True)
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    store.upsert_project(Project(id="proj_1", name="Paper", path=str(project_dir)))
    store.upsert_task(Task(id="task_1", project_id="proj_1", type="summary", title="Summarize status"))
    store.upsert_agent(Agent(id="agent_1", runner="codex", status="idle", project_id="proj_1"), ["summary"])

    scheduler_tick(store)

    assert store.get_task("task_1").status == "blocked"
    assert store.get_agent("agent_1").status == "idle"
    outbox = project_dir / ".autoresearch" / "agents" / "agent_1" / "outbox.md"
    assert "codex adapter is not configured yet" in outbox.read_text(encoding="utf-8")
    events = store.list_events(project_id="proj_1")
    assert [event["type"] for event in events] == ["task.assigned", "runner.started", "runner.blocked"]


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
    assert [event["type"] for event in store.list_events("proj_1")] == [
        "control.stop_task",
        "control.stop_agent",
        "control.pause_project",
        "control.resume_project",
    ]
    done_jsonl = project_dir / ".autoresearch" / "tasks" / "done.jsonl"
    assert "task_1" in done_jsonl.read_text(encoding="utf-8")


def test_scheduler_tick_consumes_project_inbox_control_commands(tmp_path: Path):
    project_dir = tmp_path / "paper"
    mirror = project_dir / ".autoresearch"
    mirror.mkdir(parents=True)
    inbox = mirror / "inbox.md"
    inbox.write_text(
        "# Project Inbox\n\nKeep this note.\nSTOP agent:agent_1\n",
        encoding="utf-8",
    )
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    store.upsert_project(Project(id="proj_1", name="Paper", path=str(project_dir)))
    store.upsert_agent(Agent(id="agent_1", runner="codex", status="running", project_id="proj_1"), ["summary"])

    scheduler_tick(store)
    store.update_agent_status("agent_1", "idle")
    scheduler_tick(store)

    assert store.get_agent("agent_1").status == "idle"
    inbox_text = inbox.read_text(encoding="utf-8")
    assert "Keep this note." in inbox_text
    assert "STOP agent:agent_1" not in inbox_text


def test_scheduler_tick_keeps_inbox_command_when_processing_fails(tmp_path: Path):
    class FailingStore(Store):
        def update_agent_status(self, agent_id: str, status: str) -> None:
            raise RuntimeError("database unavailable")

    project_dir = tmp_path / "paper"
    mirror = project_dir / ".autoresearch"
    mirror.mkdir(parents=True)
    inbox = mirror / "inbox.md"
    inbox.write_text(
        "# Project Inbox\n\nSTOP agent:agent_1\n",
        encoding="utf-8",
    )
    store = FailingStore(tmp_path / "control.sqlite")
    store.initialize()
    store.upsert_project(Project(id="proj_1", name="Paper", path=str(project_dir)))
    store.upsert_agent(Agent(id="agent_1", runner="codex", status="running", project_id="proj_1"), ["summary"])

    with pytest.raises(RuntimeError, match="database unavailable"):
        scheduler_tick(store)

    assert "STOP agent:agent_1" in inbox.read_text(encoding="utf-8")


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


def test_scheduler_tick_evaluates_active_monitors(tmp_path: Path):
    project_dir = tmp_path / "paper"
    (project_dir / ".autoresearch").mkdir(parents=True)
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    store.upsert_project(Project(id="proj_1", name="Paper", path=str(project_dir)))
    store.upsert_task(Task(id="task_1", project_id="proj_1", type="experiment", title="Train"))
    monitor = create_monitor(
        store,
        project_id="proj_1",
        task_id="task_1",
        remote_profile="default",
        check_command="tail -n 50 train.log",
        interval_seconds=60,
        success_pattern="DONE",
    )

    scheduler_tick(store, monitor_runner=lambda _project, _monitor: "DONE")

    assert store.get_monitor(monitor.id).status == "succeeded"
    assert store.get_task("task_1").status == "succeeded"
    latest = project_dir / ".autoresearch" / "runs" / "latest.md"
    assert monitor.id in latest.read_text(encoding="utf-8")


def test_scheduler_tick_leaves_monitor_active_when_remote_config_is_missing(tmp_path: Path):
    project_dir = tmp_path / "paper"
    mirror = project_dir / ".autoresearch"
    mirror.mkdir(parents=True)
    (mirror / "project.yaml").write_text("name: Paper\n", encoding="utf-8")
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    store.upsert_project(Project(id="proj_1", name="Paper", path=str(project_dir)))
    monitor = create_monitor(
        store,
        project_id="proj_1",
        task_id=None,
        remote_profile="default",
        check_command="tail -n 50 train.log",
        interval_seconds=60,
        success_pattern="DONE",
    )

    scheduler_tick(store)

    assert store.get_monitor(monitor.id).status == "active"
