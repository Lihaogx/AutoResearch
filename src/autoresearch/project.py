from __future__ import annotations

import hashlib
from pathlib import Path

import yaml

from autoresearch.db import Store
from autoresearch.models import Project


DEFAULT_AGENTS = ("idea_agent", "code_agent")


def project_id_for(path: Path) -> str:
    digest = hashlib.sha1(str(path.resolve()).encode("utf-8")).hexdigest()[:12]
    return f"proj_{digest}"


def ensure_file(path: Path, content: str = "") -> None:
    if path.exists():
        if not path.is_file():
            raise FileExistsError(f"Required file path exists but is not a file: {path}")
        return
    path.write_text(content, encoding="utf-8")


def ensure_project_config(path: Path, project: Project) -> None:
    content = yaml.safe_dump(
        {"id": project.id, "name": project.name, "path": project.path},
        sort_keys=False,
    )
    if not path.exists():
        path.write_text(content, encoding="utf-8")
        return
    if not path.is_file():
        raise FileExistsError(f"Required file path exists but is not a file: {path}")

    existing = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    expected = {"id": project.id, "name": project.name, "path": project.path}
    if any(existing.get(key) != value for key, value in expected.items()):
        raise ValueError(
            "Project mirror is already initialized with different metadata: "
            f"{path}"
        )


def init_project(project_path: str | Path, name: str, store: Store) -> Project:
    project_dir = Path(project_path).expanduser().resolve()
    project_dir.mkdir(parents=True, exist_ok=True)
    root = project_dir / ".autoresearch"
    root.mkdir(parents=True, exist_ok=True)
    project = Project(id=project_id_for(project_dir), name=name, path=str(project_dir), status="active")
    ensure_project_config(root / "project.yaml", project)

    for directory in [
        root / "memory",
        root / "tasks",
        root / "approvals" / "pending",
        root / "approvals" / "resolved",
        root / "runs",
    ]:
        directory.mkdir(parents=True, exist_ok=True)

    for agent_id in DEFAULT_AGENTS:
        agent_root = root / "agents" / agent_id
        agent_root.mkdir(parents=True, exist_ok=True)
        ensure_file(agent_root / "inbox.md", f"# {agent_id} Inbox\n\n")
        ensure_file(agent_root / "outbox.md", f"# {agent_id} Outbox\n\n")
        ensure_file(agent_root / "state.md", f"# {agent_id} State\n\nStatus: idle\n")
        ensure_file(agent_root / "log.jsonl", "")

    ensure_file(root / "inbox.md", "# Project Inbox\n\n")
    ensure_file(root / "status.md", f"# {name} Status\n\n## Pending Approvals\n\nNone.\n")
    ensure_file(root / "memory" / "profile.md", f"# {name} Profile\n\n")
    ensure_file(root / "memory" / "decisions.md", "# Decisions\n\n")
    ensure_file(root / "memory" / "working_summary.md", "# Working Summary\n\n")
    ensure_file(root / "memory" / "long_term.md", "# Long-Term Memory\n\n")
    ensure_file(root / "tasks" / "open.jsonl", "")
    ensure_file(root / "tasks" / "done.jsonl", "")
    ensure_file(root / "tasks" / "approvals.jsonl", "")
    ensure_file(root / "runs" / "latest.md", "# Latest Run\n\n")

    store.upsert_project(project)
    return project
