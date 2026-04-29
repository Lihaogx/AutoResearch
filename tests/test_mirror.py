from pathlib import Path

from autoresearch.mirror import (
    append_agent_log,
    append_agent_outbox,
    render_project_status,
    write_agent_state,
    write_approval_mirrors,
    write_jsonl,
)
from autoresearch.models import Agent, Approval, Project, Task
from autoresearch.runners import RunnerResult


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


def test_write_agent_state_includes_current_task(tmp_path: Path):
    project = Project(id="proj_1", name="Example", path=str(tmp_path))
    agent = Agent(id="agent_1", runner="echo", status="running", project_id=project.id)
    task = Task(id="task_1", project_id=project.id, type="summary", title="Summarize")

    write_agent_state(project, agent, task)

    state = tmp_path / ".autoresearch" / "agents" / "agent_1" / "state.md"
    text = state.read_text(encoding="utf-8")
    assert "# Agent agent_1" in text
    assert "- Runner: echo" in text
    assert "- Status: running" in text
    assert "- Current task: task_1" in text


def test_append_agent_outbox_appends_markdown_sections(tmp_path: Path):
    project = Project(id="proj_1", name="Example", path=str(tmp_path))
    agent = Agent(id="agent_1", runner="echo", status="idle", project_id=project.id)
    task = Task(id="task_1", project_id=project.id, type="summary", title="Summarize")
    result = RunnerResult(status="succeeded", summary="Done", output="A" * 600)

    append_agent_outbox(project, agent, task, result)
    append_agent_outbox(project, agent, task, result)

    outbox = tmp_path / ".autoresearch" / "agents" / "agent_1" / "outbox.md"
    text = outbox.read_text(encoding="utf-8")
    assert text.count("## Task task_1") == 2
    assert "- Status: succeeded" in text
    assert "Done" in text
    assert ("A" * 500) in text
    assert ("A" * 501) not in text


def test_append_agent_log_appends_jsonl(tmp_path: Path):
    project = Project(id="proj_1", name="Example", path=str(tmp_path))
    agent = Agent(id="agent_1", runner="echo", status="idle", project_id=project.id)

    append_agent_log(project, agent, "runner.started", {"task_id": "task_1"})
    append_agent_log(project, agent, "runner.succeeded", {"task_id": "task_1"})

    log = tmp_path / ".autoresearch" / "agents" / "agent_1" / "log.jsonl"
    assert log.read_text(encoding="utf-8").splitlines() == [
        '{"event_type": "runner.started", "payload": {"task_id": "task_1"}}',
        '{"event_type": "runner.succeeded", "payload": {"task_id": "task_1"}}',
    ]
