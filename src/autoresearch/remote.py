from __future__ import annotations

import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class RemoteProfile:
    host: str
    user: str
    port: int = 22
    workdir: str | None = None


def build_ssh_command(profile: RemoteProfile, command: list[str]) -> list[str]:
    shell_command = " ".join(shlex.quote(part) for part in command)
    if profile.workdir:
        shell_command = f"cd {shlex.quote(profile.workdir)} && {shell_command}"
    return ["ssh", "-p", str(profile.port), f"{profile.user}@{profile.host}", shell_command]


def run_read_only(
    profile: RemoteProfile,
    command: list[str],
    timeout: int = 30,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        build_ssh_command(profile, command),
        check=False,
        text=True,
        capture_output=True,
        timeout=timeout,
    )


def build_remote_tail_command(log_path: str) -> list[str]:
    return ["tail", "-n", "80", "--", log_path]


def load_remote_profile(project_path: str | Path, profile_name: str = "default") -> RemoteProfile:
    project_dir = Path(project_path).expanduser().resolve()
    config_path = project_dir / ".autoresearch" / "project.yaml"
    config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    remote = (config.get("remote") or {}).get(profile_name)
    if not remote:
        raise ValueError(f"Missing remote.{profile_name} in {config_path}")
    return RemoteProfile(
        host=remote["host"],
        user=remote["user"],
        port=int(remote.get("port", 22)),
        workdir=remote.get("workdir"),
    )
