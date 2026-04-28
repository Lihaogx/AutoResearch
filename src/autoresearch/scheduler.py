from __future__ import annotations

import time
from pathlib import Path

from autoresearch.db import Store
from autoresearch.inbox import parse_inbox_commands
from autoresearch.mirror import render_project_status, write_approval_mirrors


def scheduler_tick(store: Store) -> None:
    for project in store.list_projects():
        _handle_project_inbox(store, project.id, Path(project.path) / ".autoresearch" / "inbox.md")
        refreshed = store.get_project(project.id) or project
        tasks = store.list_tasks(refreshed.id)
        approvals = store.list_approvals(refreshed.id)
        write_approval_mirrors(refreshed, approvals)
        status = render_project_status(refreshed, tasks, approvals)
        status_path = Path(refreshed.path) / ".autoresearch" / "status.md"
        status_path.parent.mkdir(parents=True, exist_ok=True)
        status_path.write_text(status, encoding="utf-8")


def scheduler_loop(store: Store, interval: int) -> None:
    while True:
        scheduler_tick(store)
        time.sleep(interval)


def _handle_project_inbox(store: Store, project_id: str, inbox_path: Path) -> None:
    if not inbox_path.exists():
        return
    for command in parse_inbox_commands(inbox_path.read_text(encoding="utf-8")):
        if command["type"] == "pause_project":
            store.update_project_status(project_id, "paused")
        elif command["type"] == "resume_project":
            store.update_project_status(project_id, "active")
        elif command["type"] == "stop_task":
            task = store.get_task(command["id"])
            if task and task.project_id == project_id:
                store.update_task_status(command["id"], "cancelled")
        elif command["type"] == "stop_agent":
            agent = store.get_agent(command["id"])
            if agent and agent.project_id == project_id:
                store.update_agent_status(command["id"], "stopped")
