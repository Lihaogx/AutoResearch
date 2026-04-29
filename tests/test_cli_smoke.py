from pathlib import Path
import subprocess

import pytest
import yaml

from autoresearch.cli import build_parser
from autoresearch.cli import main
from autoresearch.remote import RemoteProfile


def test_parser_has_init_project_command():
    parser = build_parser()
    args = parser.parse_args(["init-project", "/tmp/example", "--name", "Example"])
    assert args.command == "init-project"
    assert args.project_path == "/tmp/example"
    assert args.name == "Example"


def test_status_requires_project():
    parser = build_parser()

    with pytest.raises(SystemExit):
        parser.parse_args(["status"])


def test_task_create_and_status_flow(tmp_path: Path, capsys):
    project_dir = tmp_path / "paper"
    db_path = tmp_path / "control.sqlite"

    assert main(["--db", str(db_path), "init-project", str(project_dir), "--name", "Paper"]) == 0
    assert (
        main(
            [
                "--db",
                str(db_path),
                "task",
                "create",
                "--project",
                str(project_dir),
                "--type",
                "coding",
                "--title",
                "Fix parser",
            ]
        )
        == 0
    )
    assert main(["--db", str(db_path), "status", "--project", str(project_dir)]) == 0
    assert main(["--db", str(db_path), "task", "list", "--project", str(project_dir)]) == 0

    output = capsys.readouterr().out
    assert "Created task task_" in output
    assert "Fix parser" in output
    assert "\tnew\tcoding\tFix parser" in output


def test_approvals_cli_flow(tmp_path: Path, capsys):
    from autoresearch.approvals import create_approval
    from autoresearch.db import Store

    project_dir = tmp_path / "paper"
    db_path = tmp_path / "control.sqlite"
    assert main(["--db", str(db_path), "init-project", str(project_dir), "--name", "Paper"]) == 0
    store = Store(db_path)
    approval = create_approval(
        store,
        project_id=store.get_project_by_path(project_dir).id,
        task_id=None,
        agent_id="code_agent",
        risk="high",
        action="install_dependency",
        summary="Install package",
        notify=None,
    )

    assert main(["--db", str(db_path), "approvals", "list", "--project", str(project_dir)]) == 0
    assert main(["--db", str(db_path), "approvals", "show", approval.id]) == 0
    assert main(["--db", str(db_path), "approvals", "approve", approval.id]) == 0
    assert (
        main(
            [
                "--db",
                str(db_path),
                "approvals",
                "reject",
                approval.id,
                "--reason",
                "Not needed",
            ]
        )
        == 0
    )

    output = capsys.readouterr().out
    assert approval.id in output
    assert "Install package" in output
    assert "Approved" in output
    assert "Rejected" in output


@pytest.mark.parametrize(
    "argv",
    [
        ["approvals", "approve", "appr_missing"],
        ["approvals", "reject", "appr_missing", "--reason", "No"],
    ],
)
def test_approval_mutations_report_unknown_id_cleanly(tmp_path: Path, argv: list[str]):
    db_path = tmp_path / "control.sqlite"

    with pytest.raises(SystemExit, match="Unknown approval: appr_missing"):
        main(["--db", str(db_path), *argv])


def test_agent_cli_list_send_and_stop(tmp_path: Path, capsys):
    from autoresearch.agents import register_agent
    from autoresearch.db import Store

    project_dir = tmp_path / "paper"
    db_path = tmp_path / "control.sqlite"
    assert main(["--db", str(db_path), "init-project", str(project_dir), "--name", "Paper"]) == 0
    store = Store(db_path)
    project = store.get_project_by_path(project_dir)
    register_agent(store, "code_agent", "codex", ["coding"], project_id=project.id)

    assert main(["--db", str(db_path), "agent", "list"]) == 0
    assert main(["--db", str(db_path), "agent", "send", "code_agent", "--message", "Please inspect"]) == 0
    assert main(["--db", str(db_path), "agent", "stop", "code_agent"]) == 0

    output = capsys.readouterr().out
    assert "code_agent\tidle\tcodex" in output
    assert "Sent message to code_agent" in output
    assert "Stopped code_agent" in output
    inbox = project_dir / ".autoresearch" / "agents" / "code_agent" / "inbox.md"
    assert "Please inspect" in inbox.read_text(encoding="utf-8")
    assert store.get_agent("code_agent").status == "stopped"


def test_agent_register_cli_requires_capability():
    parser = build_parser()

    with pytest.raises(SystemExit):
        parser.parse_args(["agent", "register", "agent_1", "--runner", "echo"])


def test_agent_register_cli_registers_project_scoped_agent(tmp_path: Path, capsys):
    from autoresearch.db import Store

    project_dir = tmp_path / "paper"
    db_path = tmp_path / "control.sqlite"
    assert main(["--db", str(db_path), "init-project", str(project_dir), "--name", "Paper"]) == 0

    assert (
        main(
            [
                "--db",
                str(db_path),
                "agent",
                "register",
                "echo_agent",
                "--runner",
                "echo",
                "--capability",
                "summary",
                "--capability",
                "coding",
                "--project",
                str(project_dir),
            ]
        )
        == 0
    )

    store = Store(db_path)
    project = store.get_project_by_path(project_dir)
    agent = store.get_agent("echo_agent")
    assert agent.runner == "echo"
    assert agent.status == "idle"
    assert agent.project_id == project.id
    assert store.find_idle_agent(project.id, "coding").id == "echo_agent"
    assert "Registered agent echo_agent" in capsys.readouterr().out


def test_agent_register_cli_registers_global_agent(tmp_path: Path):
    from autoresearch.db import Store

    db_path = tmp_path / "control.sqlite"

    assert (
        main(
            [
                "--db",
                str(db_path),
                "agent",
                "register",
                "global_echo",
                "--runner",
                "echo",
                "--capability",
                "summary",
            ]
        )
        == 0
    )

    store = Store(db_path)
    agent = store.get_agent("global_echo")
    assert agent.project_id is None


def test_remote_cli_reports_missing_config_cleanly(tmp_path: Path):
    project_dir = tmp_path / "paper"
    db_path = tmp_path / "control.sqlite"
    assert main(["--db", str(db_path), "init-project", str(project_dir), "--name", "Paper"]) == 0

    with pytest.raises(SystemExit, match="remote.default"):
        main(["--db", str(db_path), "remote", "status", "--project", str(project_dir)])


def test_remote_cli_accepts_profile_selector(tmp_path: Path, monkeypatch, capsys):
    project_dir = tmp_path / "paper"
    db_path = tmp_path / "control.sqlite"
    assert main(["--db", str(db_path), "init-project", str(project_dir), "--name", "Paper"]) == 0
    (project_dir / ".autoresearch" / "project.yaml").write_text(
        yaml.safe_dump(
            {
                "name": "Paper",
                "remote": {
                    "gpu": {
                        "host": "gpu.server",
                        "user": "lh",
                        "port": 20962,
                        "workdir": "/home/lh/project",
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    calls = {}

    def fake_run_read_only(profile: RemoteProfile, command: list[str]):
        calls["profile"] = profile
        calls["command"] = command
        return subprocess.CompletedProcess(command, 0, stdout="ok\n", stderr="")

    monkeypatch.setattr("autoresearch.cli.run_read_only", fake_run_read_only)

    assert (
        main(
            [
                "--db",
                str(db_path),
                "remote",
                "status",
                "--project",
                str(project_dir),
                "--profile",
                "gpu",
            ]
        )
        == 0
    )

    assert calls["profile"] == RemoteProfile(
        host="gpu.server",
        user="lh",
        port=20962,
        workdir="/home/lh/project",
    )
    assert calls["command"] == ["pwd"]
    output = capsys.readouterr().out
    assert "Initialized project Paper" in output
    assert output.endswith("ok\n")
