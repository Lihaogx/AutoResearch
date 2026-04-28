from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Project:
    id: str
    name: str
    path: str
    status: str = "active"


@dataclass(frozen=True)
class Task:
    id: str
    project_id: str
    type: str
    title: str
    status: str = "new"


@dataclass(frozen=True)
class Agent:
    id: str
    runner: str
    status: str = "registered"
    project_id: str | None = None


@dataclass(frozen=True)
class Approval:
    id: str
    project_id: str
    task_id: str | None
    agent_id: str | None
    risk: str
    action: str
    summary: str
    status: str = "pending"
    command: str | None = None
    reason: str | None = None
