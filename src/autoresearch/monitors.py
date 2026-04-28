from __future__ import annotations

from uuid import uuid4

from autoresearch.db import Store
from autoresearch.models import Monitor


def create_monitor(
    store: Store,
    project_id: str,
    task_id: str | None,
    remote_profile: str | None,
    check_command: str,
    interval_seconds: int,
    failure_pattern: str | None = None,
    success_pattern: str | None = None,
) -> Monitor:
    monitor = Monitor(
        id=f"mon_{uuid4().hex[:12]}",
        project_id=project_id,
        task_id=task_id,
        remote_profile=remote_profile,
        check_command=check_command,
        interval_seconds=interval_seconds,
        failure_pattern=failure_pattern,
        success_pattern=success_pattern,
        last_seen=None,
        status="active",
    )
    store.upsert_monitor(monitor)
    return monitor


def evaluate_output(output: str, failure_pattern: str | None, success_pattern: str | None) -> str:
    if failure_pattern and failure_pattern in output:
        return "failed"
    if success_pattern and success_pattern in output:
        return "succeeded"
    return "active"
