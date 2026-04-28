from pathlib import Path

from autoresearch.approvals import approve, create_approval, reject
from autoresearch.db import Store
from autoresearch.models import Project, Task


def seed_project(store: Store, tmp_path: Path) -> Project:
    project = Project(id="proj_1", name="Example", path=str(tmp_path / "p"))
    store.upsert_project(project)
    return project


def test_create_approval_defaults_to_pending(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    seed_project(store, tmp_path)
    store.upsert_task(Task(id="task_1", project_id="proj_1", type="experiment", title="Train"))

    approval = create_approval(
        store,
        project_id="proj_1",
        task_id="task_1",
        agent_id="code_agent",
        risk="high",
        action="run_remote_command",
        summary="Start remote training",
        command="ssh server train",
        reason="Validate model",
        notify=None,
    )

    assert approval.status == "pending"
    assert store.get_approval(approval.id) == approval


def test_approve_and_reject_change_status(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    seed_project(store, tmp_path)
    approval = create_approval(
        store,
        "proj_1",
        None,
        None,
        "high",
        "install_dependency",
        "Install package",
        notify=None,
    )

    assert approve(store, approval.id).status == "approved"
    assert reject(store, approval.id, "Not needed").status == "rejected"
    assert store.get_approval(approval.id).reason == "Not needed"


def test_approval_changes_sync_project_mirror(tmp_path: Path):
    from autoresearch.project import init_project

    project_dir = tmp_path / "paper"
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    project = init_project(project_dir, "Paper", store)

    approval = create_approval(
        store,
        project_id=project.id,
        task_id=None,
        agent_id="code_agent",
        risk="high",
        action="install_dependency",
        summary="Install package",
        notify=None,
    )

    approvals_jsonl = project_dir / ".autoresearch" / "tasks" / "approvals.jsonl"
    pending_md = project_dir / ".autoresearch" / "approvals" / "pending" / f"{approval.id}.md"
    assert approval.id in approvals_jsonl.read_text(encoding="utf-8")
    assert pending_md.exists()

    approve(store, approval.id)

    assert approval.id not in approvals_jsonl.read_text(encoding="utf-8")
    assert not pending_md.exists()


def test_create_approval_can_notify(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    seed_project(store, tmp_path)
    calls = []

    create_approval(
        store,
        project_id="proj_1",
        task_id=None,
        agent_id="code_agent",
        risk="high",
        action="install_dependency",
        summary="Install package",
        notify=lambda title, message: calls.append((title, message)) or True,
        project_name="Example",
    )

    assert calls == [("AutoResearch: Example approval needed", "Install package")]


def test_create_approval_notifies_by_default(tmp_path: Path, monkeypatch):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    seed_project(store, tmp_path)
    calls = []
    monkeypatch.setattr(
        "autoresearch.approvals.notify_macos",
        lambda title, message: calls.append((title, message)) or True,
    )

    create_approval(
        store,
        project_id="proj_1",
        task_id=None,
        agent_id="code_agent",
        risk="high",
        action="install_dependency",
        summary="Install package",
    )

    assert calls == [("AutoResearch: Example approval needed", "Install package")]
