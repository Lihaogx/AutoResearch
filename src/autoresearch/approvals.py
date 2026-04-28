from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from uuid import uuid4

from autoresearch.db import Store
from autoresearch.mirror import write_approval_mirrors
from autoresearch.models import Approval
from autoresearch.notify import build_approval_notification, notify_macos


_DEFAULT_NOTIFY = object()


def create_approval(
    store: Store,
    project_id: str,
    task_id: str | None,
    agent_id: str | None,
    risk: str,
    action: str,
    summary: str,
    command: str | None = None,
    reason: str | None = None,
    notify: Callable[[str, str], bool] | None | object = _DEFAULT_NOTIFY,
    project_name: str | None = None,
) -> Approval:
    approval = Approval(
        id=f"appr_{uuid4().hex[:12]}",
        project_id=project_id,
        task_id=task_id,
        agent_id=agent_id,
        risk=risk,
        action=action,
        summary=summary,
        command=command,
        reason=reason,
        status="pending",
    )
    store.upsert_approval(approval)
    sync_approval_mirrors(store, project_id)
    if notify is _DEFAULT_NOTIFY:
        notify = notify_macos
    project = store.get_project(project_id)
    notification_project_name = project_name or (project.name if project else None)
    if notify and notification_project_name:
        notify(*build_approval_notification(notification_project_name, summary))
    return approval


def approve(store: Store, approval_id: str) -> Approval:
    approval = _require_approval(store, approval_id)
    updated = replace(approval, status="approved")
    store.upsert_approval(updated)
    sync_approval_mirrors(store, updated.project_id)
    return updated


def reject(store: Store, approval_id: str, reason: str) -> Approval:
    approval = _require_approval(store, approval_id)
    updated = replace(approval, status="rejected", reason=reason)
    store.upsert_approval(updated)
    sync_approval_mirrors(store, updated.project_id)
    return updated


def sync_approval_mirrors(store: Store, project_id: str) -> None:
    project = store.get_project(project_id)
    if project is None:
        return
    write_approval_mirrors(project, store.list_approvals(project_id))


def _require_approval(store: Store, approval_id: str) -> Approval:
    approval = store.get_approval(approval_id)
    if approval is None:
        raise ValueError(f"Unknown approval: {approval_id}")
    return approval
