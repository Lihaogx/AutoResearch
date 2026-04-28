from pathlib import Path

from autoresearch.approvals import create_approval
from autoresearch.db import Store
from autoresearch.project import init_project
from autoresearch.scheduler import scheduler_tick
from autoresearch.tasks import create_task


def test_project_task_approval_status_flow(tmp_path: Path):
    store = Store(tmp_path / "data" / "control.sqlite")
    store.initialize()
    project = init_project(tmp_path / "paper", "Paper", store)
    task = create_task(store, project.id, "experiment", "Run small experiment")
    approval = create_approval(
        store,
        project_id=project.id,
        task_id=task.id,
        agent_id="code_agent",
        risk="high",
        action="run_remote_command",
        summary="Run remote experiment",
        notify=None,
    )

    scheduler_tick(store)

    status = Path(project.path, ".autoresearch", "status.md").read_text(encoding="utf-8")
    assert task.id in status
    assert approval.id in status
    assert "Run remote experiment" in status
