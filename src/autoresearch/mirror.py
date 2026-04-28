from __future__ import annotations

import json
from pathlib import Path

from autoresearch.models import Approval, Project, Task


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
