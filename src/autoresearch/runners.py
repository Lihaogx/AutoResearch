from __future__ import annotations

from dataclasses import dataclass

from autoresearch.models import Agent, Project, Task


@dataclass(frozen=True)
class RunnerResult:
    status: str
    summary: str
    output: str


def run_task_with_agent(project: Project, task: Task, agent: Agent) -> RunnerResult:
    if agent.runner == "echo":
        return RunnerResult(
            status="succeeded",
            summary=f"Echo runner completed task {task.id} ({task.type}: {task.title}) for agent {agent.id}.",
            output="\n".join(
                [
                    f"project_id={project.id}",
                    f"task_id={task.id}",
                    f"task_type={task.type}",
                    f"task_title={task.title}",
                    f"agent_id={agent.id}",
                    f"runner={agent.runner}",
                ]
            ),
        )
    if agent.runner in {"codex", "claude", "api"}:
        summary = f"{agent.runner} adapter is not configured yet for agent {agent.id}."
        return RunnerResult(status="blocked", summary=summary, output=summary)
    summary = f"Unknown runner '{agent.runner}' for agent {agent.id}."
    return RunnerResult(status="failed", summary=summary, output=summary)
