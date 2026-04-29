from pathlib import Path
import sqlite3

import pytest

from autoresearch.db import Store
from autoresearch.models import Monitor, Project, Task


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


def test_store_enforces_project_relationships(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()

    with store.connect() as con:
        with pytest.raises(sqlite3.IntegrityError):
            con.execute(
                """
                INSERT INTO tasks (id, project_id, type, title, status)
                VALUES (?, ?, ?, ?, ?)
                """,
                ("task_1", "missing_project", "coding", "Fix parser", "new"),
            )


def test_status_update_helpers(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    project = Project(id="proj_1", name="Example", path="/tmp/example")
    store.upsert_project(project)
    task = Task(id="task_1", project_id=project.id, type="coding", title="Fix parser")
    store.upsert_task(task)

    store.update_project_status(project.id, "paused")
    store.update_task_status(task.id, "cancelled")

    assert store.get_project(project.id).status == "paused"
    assert store.get_task(task.id).status == "cancelled"


def test_update_monitor_status_preserves_last_seen_when_not_supplied(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    project = Project(id="proj_1", name="Example", path="/tmp/example")
    store.upsert_project(project)
    store.upsert_monitor(
        Monitor(
            id="mon_1",
            project_id=project.id,
            task_id=None,
            remote_profile="default",
            check_command="tail -n 50 train.log",
            interval_seconds=60,
            failure_pattern=None,
            success_pattern="DONE",
            last_seen="previous output",
            status="active",
        )
    )

    store.update_monitor_status("mon_1", "succeeded")

    monitor = store.get_monitor("mon_1")
    assert monitor.status == "succeeded"
    assert monitor.last_seen == "previous output"


def test_record_event_and_list_events_decode_payload(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    project = Project(id="proj_1", name="Example", path="/tmp/example")
    store.upsert_project(project)
    task = Task(id="task_1", project_id=project.id, type="summary", title="Summarize")
    store.upsert_task(task)

    store.record_event(
        project_id=project.id,
        task_id=task.id,
        agent_id="agent_1",
        event_type="runner.succeeded",
        payload={"summary": "done", "count": 1},
    )

    assert store.list_events() == [
        {
            "id": 1,
            "project_id": "proj_1",
            "task_id": "task_1",
            "agent_id": "agent_1",
            "type": "runner.succeeded",
            "payload": {"summary": "done", "count": 1},
            "created_at": store.list_events()[0]["created_at"],
        }
    ]


def test_list_events_filters_by_project_and_limits_in_id_order(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    store.upsert_project(Project(id="proj_1", name="One", path="/tmp/one"))
    store.upsert_project(Project(id="proj_2", name="Two", path="/tmp/two"))

    store.record_event("proj_1", None, None, "first", {"n": 1})
    store.record_event("proj_2", None, None, "second", {"n": 2})
    store.record_event("proj_1", None, None, "third", {"n": 3})

    events = store.list_events(project_id="proj_1", limit=1)

    assert [event["type"] for event in events] == ["first"]
