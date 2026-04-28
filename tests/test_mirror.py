from pathlib import Path

from autoresearch.mirror import render_project_status, write_jsonl
from autoresearch.models import Approval, Project, Task


def test_render_project_status_shows_pending_approvals(tmp_path: Path):
    project = Project(id="proj_1", name="Example", path=str(tmp_path))
    tasks = [Task(id="task_1", project_id="proj_1", type="coding", title="Fix parser")]
    approvals = [
        Approval(
            id="appr_1",
            project_id="proj_1",
            task_id="task_1",
            agent_id="code_agent",
            risk="high",
            action="run_remote_command",
            summary="Start remote training",
        )
    ]

    text = render_project_status(project, tasks, approvals)

    assert "## Pending Approvals" in text
    assert "appr_1" in text
    assert "Start remote training" in text


def test_write_jsonl_creates_newline_delimited_file(tmp_path: Path):
    path = tmp_path / "nested" / "rows.jsonl"

    write_jsonl(path, [{"message": "你好"}, {"message": "done"}])

    assert path.read_text(encoding="utf-8") == '{"message": "你好"}\n{"message": "done"}\n'
