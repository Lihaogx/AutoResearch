from pathlib import Path

from autoresearch.mirror import render_project_status, write_approval_mirrors, write_jsonl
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


def test_write_approval_mirrors_writes_pending_jsonl_and_markdown(tmp_path: Path):
    project = Project(id="proj_1", name="Example", path=str(tmp_path))
    approval = Approval(
        id="appr_1",
        project_id="proj_1",
        task_id="task_1",
        agent_id="code_agent",
        risk="high",
        action="run_remote_command",
        summary="Start remote training",
        command="ssh server train",
    )

    write_approval_mirrors(project, [approval])

    approvals_jsonl = tmp_path / ".autoresearch" / "tasks" / "approvals.jsonl"
    pending_md = tmp_path / ".autoresearch" / "approvals" / "pending" / "appr_1.md"
    assert '"id": "appr_1"' in approvals_jsonl.read_text(encoding="utf-8")
    assert "Start remote training" in pending_md.read_text(encoding="utf-8")
