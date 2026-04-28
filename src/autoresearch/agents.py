from __future__ import annotations

from dataclasses import dataclass

from autoresearch.db import Store
from autoresearch.models import Agent


@dataclass(frozen=True)
class Assignment:
    task_id: str
    agent_id: str


def register_agent(
    store: Store,
    agent_id: str,
    runner: str,
    capabilities: list[str],
    project_id: str | None = None,
) -> Agent:
    agent = Agent(id=agent_id, runner=runner, status="idle", project_id=project_id)
    store.upsert_agent(agent, capabilities=capabilities)
    return agent


def assign_task(store: Store, task_id: str) -> Assignment:
    task = store.get_task(task_id)
    if task is None:
        raise ValueError(f"Unknown task: {task_id}")
    agent = store.find_idle_agent(task.project_id, task.type)
    if agent is None:
        raise ValueError(f"No idle agent for task type: {task.type}")
    store.assign_task_to_agent(task.id, agent.id, task.project_id)
    return Assignment(task_id=task.id, agent_id=agent.id)
