from pathlib import Path

from autoresearch.db import Store
from autoresearch.models import Project, Task
from autoresearch.monitors import create_monitor, evaluate_output


def test_create_monitor_defaults_to_active(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    store.upsert_project(Project(id="proj_1", name="Example", path=str(tmp_path / "p")))
    store.upsert_task(Task(id="task_1", project_id="proj_1", type="experiment", title="Train"))

    monitor = create_monitor(
        store,
        project_id="proj_1",
        task_id="task_1",
        remote_profile="default",
        check_command="tail -n 50 train.log",
        interval_seconds=60,
        failure_pattern="Traceback",
        success_pattern="DONE",
    )

    assert monitor.status == "active"
    assert store.get_monitor(monitor.id) == monitor


def test_evaluate_output_detects_failure_and_success():
    assert evaluate_output("Traceback here", failure_pattern="Traceback", success_pattern=None) == "failed"
    assert evaluate_output("DONE", failure_pattern=None, success_pattern="DONE") == "succeeded"
    assert evaluate_output("still running", failure_pattern="Traceback", success_pattern="DONE") == "active"
