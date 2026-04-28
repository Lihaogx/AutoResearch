from pathlib import Path

import pytest

from autoresearch.cli import build_parser
from autoresearch.cli import main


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
