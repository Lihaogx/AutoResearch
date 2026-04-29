from __future__ import annotations

import json
from pathlib import Path

from autoresearch.models import Agent, Approval, Project, Task
from autoresearch.runners import RunnerResult


def render_project_status(project: Project, tasks: list[Task], approvals: list[Approval]) -> str:
    lines = [f"# {project.name} Status", "", "## Pending Approvals", ""]
    pending = [approval for approval in approvals if approval.status == "pending"]
    if pending:
        for approval in pending:
            lines.extend(
                [
                    f"- {approval.id}",
                    f"  Action: {approval.action}",
                    f"  Agent: {approval.agent_id or 'unknown'}",
                    f"  Risk: {approval.risk}",
                    f"  Summary: {approval.summary}",
                ]
            )
    else:
        lines.append("None.")
    lines.extend(["", "## Open Tasks", ""])
    open_tasks = [task for task in tasks if task.status not in {"succeeded", "failed", "cancelled"}]
    if open_tasks:
        for task in open_tasks:
            lines.append(f"- {task.id} [{task.status}] {task.type}: {task.title}")
    else:
        lines.append("None.")
    lines.append("")
    return "\n".join(lines)


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def write_approval_mirrors(project: Project, approvals: list[Approval]) -> None:
    pending = [approval for approval in approvals if approval.status == "pending"]
    root = Path(project.path) / ".autoresearch"
    write_jsonl(root / "tasks" / "approvals.jsonl", [_approval_to_dict(approval) for approval in pending])

    pending_root = root / "approvals" / "pending"
    pending_root.mkdir(parents=True, exist_ok=True)
    pending_ids = {approval.id for approval in pending}
    for stale in pending_root.glob("*.md"):
        if stale.stem not in pending_ids:
            stale.unlink()
    for approval in pending:
        (pending_root / f"{approval.id}.md").write_text(_render_approval_markdown(approval), encoding="utf-8")


def write_task_mirrors(project: Project, tasks: list[Task]) -> None:
    root = Path(project.path) / ".autoresearch" / "tasks"
    open_tasks = [task for task in tasks if task.status not in {"succeeded", "failed", "cancelled"}]
    done_tasks = [task for task in tasks if task.status in {"succeeded", "failed", "cancelled"}]
    write_jsonl(root / "open.jsonl", [_task_to_dict(task) for task in open_tasks])
    write_jsonl(root / "done.jsonl", [_task_to_dict(task) for task in done_tasks])


def write_agent_state(project: Project, agent: Agent, task: Task | None = None) -> None:
    root = Path(project.path) / ".autoresearch" / "agents" / agent.id
    root.mkdir(parents=True, exist_ok=True)
    current_task = task.id if task is not None else "none"
    lines = [
        f"# Agent {agent.id}",
        "",
        f"- Runner: {agent.runner}",
        f"- Status: {agent.status}",
        f"- Project: {agent.project_id or 'global'}",
        f"- Current task: {current_task}",
        "",
    ]
    (root / "state.md").write_text("\n".join(lines), encoding="utf-8")


def append_agent_outbox(project: Project, agent: Agent, task: Task, result: RunnerResult) -> None:
    root = Path(project.path) / ".autoresearch" / "agents" / agent.id
    root.mkdir(parents=True, exist_ok=True)
    excerpt = result.output[:500]
    with (root / "outbox.md").open("a", encoding="utf-8") as handle:
        handle.write(
            "\n".join(
                [
                    f"## Task {task.id}",
                    "",
                    f"- Status: {result.status}",
                    f"- Summary: {result.summary}",
                    "",
                    "### Output Excerpt",
                    "",
                    "```text",
                    excerpt,
                    "```",
                    "",
                ]
            )
        )


def append_agent_log(project: Project, agent: Agent, event_type: str, payload: dict) -> None:
    root = Path(project.path) / ".autoresearch" / "agents" / agent.id
    root.mkdir(parents=True, exist_ok=True)
    row = {"event_type": event_type, "payload": payload}
    with (root / "log.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def _task_to_dict(task: Task) -> dict[str, str]:
    return {
        "id": task.id,
        "project_id": task.project_id,
        "type": task.type,
        "title": task.title,
        "status": task.status,
    }


def _approval_to_dict(approval: Approval) -> dict[str, str | None]:
    return {
        "id": approval.id,
        "project_id": approval.project_id,
        "task_id": approval.task_id,
        "agent_id": approval.agent_id,
        "risk": approval.risk,
        "action": approval.action,
        "summary": approval.summary,
        "command": approval.command,
        "reason": approval.reason,
        "status": approval.status,
    }


def _render_approval_markdown(approval: Approval) -> str:
    lines = [
        f"# Approval {approval.id}",
        "",
        f"- Status: {approval.status}",
        f"- Risk: {approval.risk}",
        f"- Action: {approval.action}",
        f"- Agent: {approval.agent_id or 'unknown'}",
        f"- Task: {approval.task_id or 'none'}",
        "",
        "## Summary",
        "",
        approval.summary,
    ]
    if approval.command:
        lines.extend(["", "## Command", "", f"```bash\n{approval.command}\n```"])
    if approval.reason:
        lines.extend(["", "## Reason", "", approval.reason])
    lines.append("")
    return "\n".join(lines)
