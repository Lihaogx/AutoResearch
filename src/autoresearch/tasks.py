from __future__ import annotations

from uuid import uuid4

from autoresearch.db import Store
from autoresearch.models import Task


def create_task(store: Store, project_id: str, task_type: str, title: str) -> Task:
    task = Task(
        id=f"task_{uuid4().hex[:12]}",
        project_id=project_id,
        type=task_type,
        title=title,
        status="new",
    )
    store.upsert_task(task)
    return task
