from __future__ import annotations

import shlex
import subprocess
import time
from pathlib import Path

from autoresearch.agents import assign_task
from autoresearch.db import Store
from autoresearch.inbox import consume_inbox_commands
from autoresearch.mirror import render_project_status, write_approval_mirrors, write_task_mirrors
from autoresearch.models import Monitor, Project
from autoresearch.monitors import evaluate_output
from autoresearch.remote import load_remote_profile, run_read_only


def scheduler_tick(store: Store, monitor_runner=None) -> None:
    for project in store.list_projects():
        _handle_project_inbox(store, project.id, Path(project.path) / ".autoresearch" / "inbox.md")
        refreshed = store.get_project(project.id) or project
        if refreshed.status == "active":
            _assign_new_tasks(store, refreshed.id)
        _evaluate_project_monitors(store, refreshed, monitor_runner)
        tasks = store.list_tasks(refreshed.id)
        approvals = store.list_approvals(refreshed.id)
        write_approval_mirrors(refreshed, approvals)
        write_task_mirrors(refreshed, tasks)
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
    commands, remaining = consume_inbox_commands(inbox_path.read_text(encoding="utf-8"))
    for command in commands:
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
    if commands:
        inbox_path.write_text(remaining, encoding="utf-8")


def _assign_new_tasks(store: Store, project_id: str) -> None:
    for task in store.list_tasks(project_id, statuses=("new",)):
        try:
            assign_task(store, task.id)
        except ValueError:
            continue


def _evaluate_project_monitors(store: Store, project: Project, monitor_runner) -> None:
    for monitor in store.list_active_monitors():
        if monitor.project_id != project.id:
            continue
        output = _run_monitor(project, monitor, monitor_runner)
        if output is None:
            continue
        status = evaluate_output(output, monitor.failure_pattern, monitor.success_pattern)
        if status == "active":
            continue
        store.update_monitor_status(monitor.id, status, output[-4000:])
        if monitor.task_id:
            store.update_task_status(monitor.task_id, status)
        _write_latest_run(project, monitor, status, output)


def _run_monitor(project: Project, monitor: Monitor, monitor_runner) -> str | None:
    if monitor_runner is not None:
        return monitor_runner(project, monitor)
    if not monitor.remote_profile:
        return None
    try:
        profile = load_remote_profile(project.path, monitor.remote_profile)
        result = run_read_only(profile, shlex.split(monitor.check_command), timeout=30)
    except (FileNotFoundError, KeyError, ValueError, subprocess.SubprocessError, OSError):
        return None
    return result.stdout + result.stderr


def _write_latest_run(project: Project, monitor: Monitor, status: str, output: str) -> None:
    path = Path(project.path) / ".autoresearch" / "runs" / "latest.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    excerpt = output[-4000:]
    path.write_text(
        "\n".join(
            [
                "# Latest Run",
                "",
                f"- Monitor: {monitor.id}",
                f"- Status: {status}",
                f"- Task: {monitor.task_id or 'none'}",
                "",
                "## Output",
                "",
                "```text",
                excerpt,
                "```",
                "",
            ]
        ),
        encoding="utf-8",
    )
