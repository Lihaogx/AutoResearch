from __future__ import annotations

from datetime import datetime
from pathlib import Path

from autoresearch.models import Agent, Project, Task
from autoresearch.runners import RunnerResult


def append_working_summary(
    project: Project,
    task: Task,
    agent: Agent,
    result: RunnerResult,
    now: datetime | None = None,
) -> None:
    timestamp = (now or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
    path = Path(project.path) / ".autoresearch" / "memory" / "working_summary.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"- {timestamp} {task.id} {agent.id} {result.status}: {result.summary}\n")
