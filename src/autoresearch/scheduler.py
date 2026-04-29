from __future__ import annotations

import shlex
import subprocess
import time
from dataclasses import replace
from pathlib import Path

from autoresearch.agents import assign_task
from autoresearch.db import Store
from autoresearch.inbox import consume_inbox_commands
from autoresearch.memory import append_working_summary
from autoresearch.mirror import (
    append_agent_log,
    append_agent_outbox,
    render_project_status,
    write_agent_state,
    write_approval_mirrors,
    write_task_mirrors,
)
from autoresearch.models import Monitor, Project
from autoresearch.monitors import evaluate_output
from autoresearch.remote import load_remote_profile, run_read_only
from autoresearch.runners import run_task_with_agent


def scheduler_tick(store: Store, monitor_runner=None) -> None:
    assignment_executed = False
    for project in store.list_projects():
        _handle_project_inbox(store, project.id, Path(project.path) / ".autoresearch" / "inbox.md")
        refreshed = store.get_project(project.id) or project
        if refreshed.status == "active" and not assignment_executed:
            assignment_executed = _assign_new_tasks(store, refreshed.id)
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
            store.record_event(project_id, None, None, "control.pause_project", {})
        elif command["type"] == "resume_project":
            store.update_project_status(project_id, "active")
            store.record_event(project_id, None, None, "control.resume_project", {})
        elif command["type"] == "stop_task":
            task = store.get_task(command["id"])
            if task and task.project_id == project_id:
                store.update_task_status(command["id"], "cancelled")
                store.record_event(project_id, task.id, None, "control.stop_task", {"task_id": task.id})
        elif command["type"] == "stop_agent":
            agent = store.get_agent(command["id"])
            if agent and agent.project_id == project_id:
                store.update_agent_status(command["id"], "stopped")
                store.record_event(project_id, None, agent.id, "control.stop_agent", {"agent_id": agent.id})
    if commands:
        inbox_path.write_text(remaining, encoding="utf-8")


def _assign_new_tasks(store: Store, project_id: str) -> bool:
    for task in store.list_tasks(project_id, statuses=("new",)):
        try:
            assignment = assign_task(store, task.id)
        except ValueError:
            continue
        _execute_assignment(store, project_id, assignment.task_id, assignment.agent_id)
        return True
    return False


def _execute_assignment(store: Store, project_id: str, task_id: str, agent_id: str) -> None:
    project = store.get_project(project_id)
    task = store.get_task(task_id)
    agent = store.get_agent(agent_id)
    if project is None or task is None or agent is None:
        return

    store.record_event(project.id, task.id, agent.id, "task.assigned", {"runner": agent.runner})
    append_agent_log(project, agent, "task.assigned", {"task_id": task.id, "runner": agent.runner})
    write_agent_state(project, agent, task)

    store.record_event(project.id, task.id, agent.id, "runner.started", {"runner": agent.runner})
    append_agent_log(project, agent, "runner.started", {"task_id": task.id, "runner": agent.runner})
    result = run_task_with_agent(project, task, agent)
    store.update_task_status(task.id, result.status)
    store.update_agent_status(agent.id, "idle")

    idle_agent = replace(agent, status="idle")
    payload = {"status": result.status, "summary": result.summary, "output": result.output}
    store.record_event(project.id, task.id, agent.id, f"runner.{result.status}", payload)
    append_agent_outbox(project, idle_agent, task, result)
    append_agent_log(project, idle_agent, f"runner.{result.status}", payload)
    write_agent_state(project, idle_agent)
    append_working_summary(project, task, idle_agent, result)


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
