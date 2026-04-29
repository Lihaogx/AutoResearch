from pathlib import Path

from autoresearch.models import Agent, Project, Task
from autoresearch.runners import RunnerResult, run_task_with_agent


def test_echo_runner_returns_deterministic_result(tmp_path: Path):
    project = Project(id="proj_1", name="Paper", path=str(tmp_path))
    task = Task(id="task_1", project_id=project.id, type="summary", title="Summarize status")
    agent = Agent(id="agent_1", runner="echo", status="running", project_id=project.id)

    result = run_task_with_agent(project, task, agent)

    assert result == RunnerResult(
        status="succeeded",
        summary="Echo runner completed task task_1 (summary: Summarize status) for agent agent_1.",
        output=(
            "project_id=proj_1\n"
            "task_id=task_1\n"
            "task_type=summary\n"
            "task_title=Summarize status\n"
            "agent_id=agent_1\n"
            "runner=echo"
        ),
    )


def test_configured_future_runners_are_blocked_until_adapter_exists(tmp_path: Path):
    project = Project(id="proj_1", name="Paper", path=str(tmp_path))
    task = Task(id="task_1", project_id=project.id, type="summary", title="Summarize status")

    for runner in ["codex", "claude", "api"]:
        agent = Agent(id=f"{runner}_agent", runner=runner, status="running", project_id=project.id)
        result = run_task_with_agent(project, task, agent)

        assert result.status == "blocked"
        assert f"{runner} adapter is not configured yet" in result.summary


def test_unknown_runner_fails_clearly(tmp_path: Path):
    project = Project(id="proj_1", name="Paper", path=str(tmp_path))
    task = Task(id="task_1", project_id=project.id, type="summary", title="Summarize status")
    agent = Agent(id="agent_1", runner="mystery", status="running", project_id=project.id)

    result = run_task_with_agent(project, task, agent)

    assert result.status == "failed"
    assert result.summary == "Unknown runner 'mystery' for agent agent_1."
