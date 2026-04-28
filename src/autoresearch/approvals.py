from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

from autoresearch.db import Store
from autoresearch.models import Approval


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
    return approval


def approve(store: Store, approval_id: str) -> Approval:
    approval = _require_approval(store, approval_id)
    updated = replace(approval, status="approved")
    store.upsert_approval(updated)
    return updated


def reject(store: Store, approval_id: str, reason: str) -> Approval:
    approval = _require_approval(store, approval_id)
    updated = replace(approval, status="rejected", reason=reason)
    store.upsert_approval(updated)
    return updated


def _require_approval(store: Store, approval_id: str) -> Approval:
    approval = store.get_approval(approval_id)
    if approval is None:
        raise ValueError(f"Unknown approval: {approval_id}")
    return approval
