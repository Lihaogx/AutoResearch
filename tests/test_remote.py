from pathlib import Path

import pytest
import yaml

from autoresearch.remote import RemoteProfile, build_remote_tail_command, build_ssh_command, load_remote_profile


def test_build_ssh_command_uses_profile():
    profile = RemoteProfile(host="server", user="lh", port=20962, workdir="/home/lh/project")

    command = build_ssh_command(profile, ["pwd"])

    assert command == ["ssh", "-p", "20962", "lh@server", "cd /home/lh/project && pwd"]


def test_build_remote_tail_command_terminates_options():
    assert build_remote_tail_command("-f") == ["tail", "-n", "80", "--", "-f"]


def test_load_remote_profile_reads_project_yaml(tmp_path: Path):
    root = tmp_path / ".autoresearch"
    root.mkdir()
    (root / "project.yaml").write_text(
        yaml.safe_dump(
            {
                "remote": {
                    "default": {
                        "host": "server",
                        "user": "lh",
                        "port": 20962,
                        "workdir": "/home/lh/project",
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    profile = load_remote_profile(tmp_path)

    assert profile == RemoteProfile(host="server", user="lh", port=20962, workdir="/home/lh/project")


def test_load_remote_profile_fails_without_config(tmp_path: Path):
    (tmp_path / ".autoresearch").mkdir()
    (tmp_path / ".autoresearch" / "project.yaml").write_text("name: Example\n", encoding="utf-8")

    with pytest.raises(ValueError, match="remote.default"):
        load_remote_profile(tmp_path)
