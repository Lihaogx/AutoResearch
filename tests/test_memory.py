from datetime import datetime
from pathlib import Path

from autoresearch.memory import append_working_summary
from autoresearch.models import Agent, Project, Task
from autoresearch.runners import RunnerResult


def test_append_working_summary_appends_bullet(tmp_path: Path):
    project = Project(id="proj_1", name="Example", path=str(tmp_path))
    task = Task(id="task_1", project_id=project.id, type="summary", title="Summarize")
    agent = Agent(id="agent_1", runner="echo", status="idle", project_id=project.id)
    result = RunnerResult(status="succeeded", summary="Summarized current status", output="ok")

    append_working_summary(project, task, agent, result, now=datetime(2026, 4, 29, 9, 30, 0))
    append_working_summary(project, task, agent, result, now=datetime(2026, 4, 29, 9, 31, 0))

    memory = tmp_path / ".autoresearch" / "memory" / "working_summary.md"
    assert memory.read_text(encoding="utf-8").splitlines() == [
        "- 2026-04-29 09:30:00 task_1 agent_1 succeeded: Summarized current status",
        "- 2026-04-29 09:31:00 task_1 agent_1 succeeded: Summarized current status",
    ]
