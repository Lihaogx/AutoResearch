# AutoResearch Control Plane Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build the first working version of the local AutoResearch control plane described in `docs/plans/2026-04-28-autoresearch-control-plane-design.md`.

**Architecture:** Implement a Python `src/` package with an `autoresearch` CLI, SQLite state store, project `.autoresearch/` file mirror, approval queue, simple scheduler, inbox command handling, remote SSH read-only helpers, and monitor records. Keep the first version intentionally local, transparent, and testable.

**Tech Stack:** Python 3.11+, standard library `argparse`, `sqlite3`, `dataclasses`, `pathlib`, `subprocess`, `json`; `PyYAML` for YAML config; `pytest` for tests.

---

## Implementation Notes

- Work in `/Users/yongerg/Desktop/codex project/autoresearch`.
- Use TDD for behavior-bearing modules.
- Keep the CLI thin. Put logic in testable modules under `src/autoresearch/`.
- Prefer deterministic IDs in tests by injecting a clock or ID generator where needed.
- The first version should not execute high-risk actions. It should create approval requests and expose approve/reject commands.
- Mac notifications should be best-effort. Tests should not require a GUI or notification permission.
- Remote helpers should support read-only checks first. Long-running remote execution is represented as an approval request in this version.

## Task 1: Python Project Scaffold

**Files:**
- Create: `pyproject.toml`
- Create: `README.md`
- Create: `src/autoresearch/__init__.py`
- Create: `src/autoresearch/cli.py`
- Create: `tests/test_cli_smoke.py`

**Step 1: Write the failing CLI smoke test**

```python
from autoresearch.cli import build_parser


def test_parser_has_init_project_command():
    parser = build_parser()
    args = parser.parse_args(["init-project", "/tmp/example", "--name", "Example"])
    assert args.command == "init-project"
    assert args.project_path == "/tmp/example"
    assert args.name == "Example"
```

**Step 2: Run the test and verify it fails**

Run:

```bash
python -m pytest tests/test_cli_smoke.py -v
```

Expected: FAIL because `autoresearch` package or `build_parser` does not exist.

**Step 3: Create minimal package and parser**

`pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "autoresearch"
version = "0.1.0"
description = "Local control plane for long-running research agents"
requires-python = ">=3.11"
dependencies = [
  "PyYAML>=6.0.1",
]

[project.optional-dependencies]
dev = [
  "pytest>=8.0",
]

[project.scripts]
autoresearch = "autoresearch.cli:main"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
```

`src/autoresearch/__init__.py`:

```python
__version__ = "0.1.0"
```

`src/autoresearch/cli.py`:

```python
from __future__ import annotations

import argparse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="autoresearch")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_project = subparsers.add_parser("init-project")
    init_project.add_argument("project_path")
    init_project.add_argument("--name", required=True)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    parser.parse_args(argv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

`README.md`:

```markdown
# AutoResearch

Local control plane for long-running research agents.
```

**Step 4: Run the test and verify it passes**

Run:

```bash
python -m pytest tests/test_cli_smoke.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add pyproject.toml README.md src/autoresearch/__init__.py src/autoresearch/cli.py tests/test_cli_smoke.py
git commit -m "feat: scaffold autoresearch package"
```

## Task 2: Core Models and SQLite Store

**Files:**
- Create: `src/autoresearch/models.py`
- Create: `src/autoresearch/db.py`
- Create: `tests/test_db.py`

**Step 1: Write failing database tests**

```python
from pathlib import Path

from autoresearch.db import Store
from autoresearch.models import Project


def test_store_initializes_schema(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()

    tables = store.table_names()
    assert "projects" in tables
    assert "tasks" in tables
    assert "agents" in tables
    assert "approvals" in tables
    assert "events" in tables
    assert "monitors" in tables


def test_register_and_get_project(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()

    project = Project(id="proj_1", name="Example", path="/tmp/example", status="active")
    store.upsert_project(project)

    loaded = store.get_project("proj_1")
    assert loaded == project
```

**Step 2: Run tests and verify failure**

Run:

```bash
python -m pytest tests/test_db.py -v
```

Expected: FAIL because `Store` and `Project` do not exist.

**Step 3: Implement dataclasses and schema**

`src/autoresearch/models.py`:

```python
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Project:
    id: str
    name: str
    path: str
    status: str = "active"


@dataclass(frozen=True)
class Task:
    id: str
    project_id: str
    type: str
    title: str
    status: str = "new"


@dataclass(frozen=True)
class Agent:
    id: str
    runner: str
    status: str = "registered"
    project_id: str | None = None


@dataclass(frozen=True)
class Approval:
    id: str
    project_id: str
    task_id: str | None
    agent_id: str | None
    risk: str
    action: str
    summary: str
    status: str = "pending"
    command: str | None = None
    reason: str | None = None
```

`src/autoresearch/db.py`:

```python
from __future__ import annotations

import sqlite3
from pathlib import Path

from autoresearch.models import Project


SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  path TEXT NOT NULL UNIQUE,
  status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL,
  type TEXT NOT NULL,
  title TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS agents (
  id TEXT PRIMARY KEY,
  runner TEXT NOT NULL,
  status TEXT NOT NULL,
  project_id TEXT
);

CREATE TABLE IF NOT EXISTS approvals (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL,
  task_id TEXT,
  agent_id TEXT,
  risk TEXT NOT NULL,
  action TEXT NOT NULL,
  summary TEXT NOT NULL,
  command TEXT,
  reason TEXT,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id TEXT,
  task_id TEXT,
  agent_id TEXT,
  type TEXT NOT NULL,
  payload TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS monitors (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL,
  task_id TEXT,
  remote_profile TEXT,
  check_command TEXT,
  interval_seconds INTEGER NOT NULL,
  failure_pattern TEXT,
  success_pattern TEXT,
  last_seen TEXT,
  status TEXT NOT NULL
);
"""


class Store:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)

    def connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self.db_path)
        con.row_factory = sqlite3.Row
        return con

    def initialize(self) -> None:
        with self.connect() as con:
            con.executescript(SCHEMA)

    def table_names(self) -> set[str]:
        with self.connect() as con:
            rows = con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        return {row["name"] for row in rows}

    def upsert_project(self, project: Project) -> None:
        with self.connect() as con:
            con.execute(
                """
                INSERT INTO projects (id, name, path, status)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                  name=excluded.name,
                  path=excluded.path,
                  status=excluded.status
                """,
                (project.id, project.name, project.path, project.status),
            )

    def get_project(self, project_id: str) -> Project | None:
        with self.connect() as con:
            row = con.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if row is None:
            return None
        return Project(id=row["id"], name=row["name"], path=row["path"], status=row["status"])
```

**Step 4: Run tests**

Run:

```bash
python -m pytest tests/test_db.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/autoresearch/models.py src/autoresearch/db.py tests/test_db.py
git commit -m "feat: add sqlite store"
```

## Task 3: Project Initialization and File Mirror

**Files:**
- Create: `src/autoresearch/project.py`
- Modify: `src/autoresearch/cli.py`
- Create: `tests/test_project_init.py`

**Step 1: Write failing project initialization test**

```python
from pathlib import Path

from autoresearch.db import Store
from autoresearch.project import init_project


def test_init_project_creates_mirror_and_registers_project(tmp_path: Path):
    project_dir = tmp_path / "paper"
    db_path = tmp_path / "data" / "control.sqlite"
    store = Store(db_path)
    store.initialize()

    project = init_project(project_dir, "Paper", store)

    root = project_dir / ".autoresearch"
    assert (root / "project.yaml").exists()
    assert (root / "inbox.md").exists()
    assert (root / "status.md").exists()
    assert (root / "memory" / "working_summary.md").exists()
    assert (root / "tasks" / "approvals.jsonl").exists()
    assert store.get_project(project.id) == project
```

**Step 2: Run test and verify failure**

Run:

```bash
python -m pytest tests/test_project_init.py -v
```

Expected: FAIL because `init_project` does not exist.

**Step 3: Implement project mirror creation**

`src/autoresearch/project.py`:

```python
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
    if not path.exists():
        path.write_text(content, encoding="utf-8")


def init_project(project_path: str | Path, name: str, store: Store) -> Project:
    project_dir = Path(project_path).expanduser().resolve()
    project_dir.mkdir(parents=True, exist_ok=True)
    root = project_dir / ".autoresearch"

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

    project = Project(id=project_id_for(project_dir), name=name, path=str(project_dir), status="active")
    ensure_file(root / "project.yaml", yaml.safe_dump({"id": project.id, "name": name, "path": str(project_dir)}))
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
```

Update `src/autoresearch/cli.py` so `init-project` accepts `--db` and calls `init_project`.

```python
from pathlib import Path

from autoresearch.db import Store
from autoresearch.project import init_project


def default_db_path() -> Path:
    return Path("data/control.sqlite")
```

Add a global `--db` option before subcommands:

```python
parser.add_argument("--db", default=str(default_db_path()))
```

In `main`:

```python
args = parser.parse_args(argv)
store = Store(args.db)
store.initialize()
if args.command == "init-project":
    project = init_project(args.project_path, args.name, store)
    print(f"Initialized project {project.name} ({project.id})")
    return 0
return 0
```

**Step 4: Run tests**

Run:

```bash
python -m pytest tests/test_project_init.py tests/test_cli_smoke.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/autoresearch/project.py src/autoresearch/cli.py tests/test_project_init.py
git commit -m "feat: initialize project mirrors"
```

## Task 4: Task CRUD and Status Rendering

**Files:**
- Modify: `src/autoresearch/db.py`
- Create: `src/autoresearch/tasks.py`
- Create: `src/autoresearch/mirror.py`
- Modify: `src/autoresearch/cli.py`
- Create: `tests/test_tasks.py`
- Create: `tests/test_mirror.py`

**Step 1: Write failing task and mirror tests**

```python
from pathlib import Path

from autoresearch.db import Store
from autoresearch.models import Project
from autoresearch.tasks import create_task


def test_create_task_defaults_to_new(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    project = Project(id="proj_1", name="Example", path=str(tmp_path / "p"))
    store.upsert_project(project)

    task = create_task(store, project.id, "coding", "Fix parser")

    assert task.status == "new"
    assert store.get_task(task.id) == task
```

```python
from pathlib import Path

from autoresearch.mirror import render_project_status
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
```

**Step 2: Run tests and verify failure**

Run:

```bash
python -m pytest tests/test_tasks.py tests/test_mirror.py -v
```

Expected: FAIL because modules and store methods do not exist.

**Step 3: Implement task persistence and status rendering**

Add to `src/autoresearch/db.py`:

```python
from autoresearch.models import Approval, Task


def _task_from_row(row: sqlite3.Row) -> Task:
    return Task(id=row["id"], project_id=row["project_id"], type=row["type"], title=row["title"], status=row["status"])
```

Methods:

```python
def upsert_task(self, task: Task) -> None: ...
def get_task(self, task_id: str) -> Task | None: ...
def list_tasks(self, project_id: str, statuses: tuple[str, ...] | None = None) -> list[Task]: ...
def list_approvals(self, project_id: str, status: str | None = None) -> list[Approval]: ...
```

`src/autoresearch/tasks.py`:

```python
from __future__ import annotations

from uuid import uuid4

from autoresearch.db import Store
from autoresearch.models import Task


def create_task(store: Store, project_id: str, task_type: str, title: str) -> Task:
    task = Task(id=f"task_{uuid4().hex[:12]}", project_id=project_id, type=task_type, title=title, status="new")
    store.upsert_task(task)
    return task
```

`src/autoresearch/mirror.py`:

```python
from __future__ import annotations

import json
from pathlib import Path

from autoresearch.models import Approval, Project, Task


def render_project_status(project: Project, tasks: list[Task], approvals: list[Approval]) -> str:
    lines = [f"# {project.name} Status", "", "## Pending Approvals", ""]
    pending = [approval for approval in approvals if approval.status == "pending"]
    if pending:
        for approval in pending:
            lines.extend([
                f"- {approval.id}",
                f"  Action: {approval.action}",
                f"  Agent: {approval.agent_id or 'unknown'}",
                f"  Risk: {approval.risk}",
                f"  Summary: {approval.summary}",
            ])
    else:
        lines.append("None.")
    lines.extend(["", "## Open Tasks", ""])
    open_tasks = [task for task in tasks if task.status not in {"succeeded", "failed", "cancelled"}]
    if open_tasks:
        for task in open_tasks:
            lines.append(f"- {task.id} [{task.status}] {task.type}: {task.title}")
    else:
        lines.append("None.")
    lines.append("")
    return "\n".join(lines)


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
```

Add CLI subcommands:

```bash
autoresearch task create --project /path --type coding --title "..."
autoresearch task list --project /path
autoresearch status --project /path
```

Use `Store.get_project_by_path(path)` to find the project. Implement that method in `db.py`.

**Step 4: Run tests**

Run:

```bash
python -m pytest tests/test_tasks.py tests/test_mirror.py tests/test_cli_smoke.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/autoresearch/db.py src/autoresearch/tasks.py src/autoresearch/mirror.py src/autoresearch/cli.py tests/test_tasks.py tests/test_mirror.py
git commit -m "feat: add task queue and status mirror"
```

## Task 5: Approval Queue and CLI

**Files:**
- Modify: `src/autoresearch/db.py`
- Create: `src/autoresearch/approvals.py`
- Modify: `src/autoresearch/mirror.py`
- Modify: `src/autoresearch/cli.py`
- Create: `tests/test_approvals.py`

**Step 1: Write failing approval tests**

```python
from pathlib import Path

from autoresearch.approvals import approve, create_approval, reject
from autoresearch.db import Store


def test_create_approval_defaults_to_pending(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()

    approval = create_approval(
        store,
        project_id="proj_1",
        task_id="task_1",
        agent_id="code_agent",
        risk="high",
        action="run_remote_command",
        summary="Start remote training",
        command="ssh server train",
        reason="Validate model",
    )

    assert approval.status == "pending"
    assert store.get_approval(approval.id) == approval


def test_approve_and_reject_change_status(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    approval = create_approval(store, "proj_1", None, None, "high", "install_dependency", "Install package")

    assert approve(store, approval.id).status == "approved"
    assert reject(store, approval.id, "Not needed").status == "rejected"
    assert store.get_approval(approval.id).reason == "Not needed"
```

**Step 2: Run tests and verify failure**

Run:

```bash
python -m pytest tests/test_approvals.py -v
```

Expected: FAIL because approval methods do not exist.

**Step 3: Implement approval persistence**

`src/autoresearch/approvals.py`:

```python
from __future__ import annotations

from uuid import uuid4

from autoresearch.db import Store
from autoresearch.models import Approval


def create_approval(
    store: Store,
    project_id: str,
    task_id: str | None,
    agent_id: str | None,
    risk: str,
    action: str,
    summary: str,
    command: str | None = None,
    reason: str | None = None,
) -> Approval:
    approval = Approval(
        id=f"appr_{uuid4().hex[:12]}",
        project_id=project_id,
        task_id=task_id,
        agent_id=agent_id,
        risk=risk,
        action=action,
        summary=summary,
        command=command,
        reason=reason,
        status="pending",
    )
    store.upsert_approval(approval)
    return approval


def approve(store: Store, approval_id: str) -> Approval:
    approval = store.get_approval(approval_id)
    if approval is None:
        raise ValueError(f"Unknown approval: {approval_id}")
    updated = Approval(**{**approval.__dict__, "status": "approved"})
    store.upsert_approval(updated)
    return updated


def reject(store: Store, approval_id: str, reason: str) -> Approval:
    approval = store.get_approval(approval_id)
    if approval is None:
        raise ValueError(f"Unknown approval: {approval_id}")
    updated = Approval(**{**approval.__dict__, "status": "rejected", "reason": reason})
    store.upsert_approval(updated)
    return updated
```

Add `Store.upsert_approval`, `Store.get_approval`, and `Store.list_approvals`.

Update mirror sync so pending approvals are written to:

```text
.autoresearch/tasks/approvals.jsonl
.autoresearch/approvals/pending/<approval_id>.md
```

Add CLI:

```bash
autoresearch approvals list --project /path
autoresearch approvals show APPROVAL_ID
autoresearch approvals approve APPROVAL_ID
autoresearch approvals reject APPROVAL_ID --reason "..."
```

**Step 4: Run tests**

Run:

```bash
python -m pytest tests/test_approvals.py tests/test_mirror.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/autoresearch/db.py src/autoresearch/approvals.py src/autoresearch/mirror.py src/autoresearch/cli.py tests/test_approvals.py
git commit -m "feat: add approval workflow"
```

## Task 6: macOS Approval Notifications

**Files:**
- Create: `src/autoresearch/notify.py`
- Modify: `src/autoresearch/approvals.py`
- Create: `tests/test_notify.py`

**Step 1: Write failing notifier tests**

```python
from autoresearch.notify import build_approval_notification


def test_build_approval_notification():
    title, message = build_approval_notification("PH_IDEA", "Start remote training")

    assert title == "AutoResearch: PH_IDEA approval needed"
    assert "Start remote training" in message
```

**Step 2: Run tests and verify failure**

Run:

```bash
python -m pytest tests/test_notify.py -v
```

Expected: FAIL because `notify.py` does not exist.

**Step 3: Implement best-effort notification helper**

`src/autoresearch/notify.py`:

```python
from __future__ import annotations

import platform
import subprocess


def build_approval_notification(project_name: str, summary: str) -> tuple[str, str]:
    return f"AutoResearch: {project_name} approval needed", summary


def notify_macos(title: str, message: str) -> bool:
    if platform.system() != "Darwin":
        return False
    script = f'display notification "{message.replace(chr(34), chr(39))}" with title "{title.replace(chr(34), chr(39))}"'
    try:
        subprocess.run(["osascript", "-e", script], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return False
    return True
```

In `approvals.py`, keep notification optional and injected:

```python
def create_approval(..., notify: Callable[[str, str], bool] | None = None, project_name: str | None = None) -> Approval:
    ...
    if notify and project_name:
        notify(*build_approval_notification(project_name, summary))
```

**Step 4: Run tests**

Run:

```bash
python -m pytest tests/test_notify.py tests/test_approvals.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/autoresearch/notify.py src/autoresearch/approvals.py tests/test_notify.py tests/test_approvals.py
git commit -m "feat: notify for pending approvals"
```

## Task 7: Inbox Command Parser for Stop, Pause, and Resume

**Files:**
- Create: `src/autoresearch/inbox.py`
- Modify: `src/autoresearch/db.py`
- Create: `tests/test_inbox.py`

**Step 1: Write failing parser tests**

```python
from autoresearch.inbox import parse_inbox_commands


def test_parse_stop_and_pause_commands():
    text = """
    Please check this.

    STOP task:task_1
    STOP agent:code_agent
    PAUSE project
    RESUME project
    """

    commands = parse_inbox_commands(text)

    assert commands == [
        {"type": "stop_task", "id": "task_1"},
        {"type": "stop_agent", "id": "code_agent"},
        {"type": "pause_project"},
        {"type": "resume_project"},
    ]
```

**Step 2: Run test and verify failure**

Run:

```bash
python -m pytest tests/test_inbox.py -v
```

Expected: FAIL because parser does not exist.

**Step 3: Implement parser and basic handlers**

`src/autoresearch/inbox.py`:

```python
from __future__ import annotations


def parse_inbox_commands(text: str) -> list[dict[str, str]]:
    commands: list[dict[str, str]] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("STOP task:"):
            commands.append({"type": "stop_task", "id": line.removeprefix("STOP task:").strip()})
        elif line.startswith("STOP agent:"):
            commands.append({"type": "stop_agent", "id": line.removeprefix("STOP agent:").strip()})
        elif line == "PAUSE project":
            commands.append({"type": "pause_project"})
        elif line == "RESUME project":
            commands.append({"type": "resume_project"})
    return commands
```

Add store methods:

```python
def update_task_status(self, task_id: str, status: str) -> None: ...
def update_agent_status(self, agent_id: str, status: str) -> None: ...
def update_project_status(self, project_id: str, status: str) -> None: ...
```

**Step 4: Run tests**

Run:

```bash
python -m pytest tests/test_inbox.py tests/test_db.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/autoresearch/inbox.py src/autoresearch/db.py tests/test_inbox.py
git commit -m "feat: parse inbox control commands"
```

## Task 8: Agent Registry and Simple Assignment

**Files:**
- Modify: `src/autoresearch/db.py`
- Create: `src/autoresearch/agents.py`
- Create: `tests/test_agents.py`

**Step 1: Write failing assignment tests**

```python
from pathlib import Path

from autoresearch.agents import assign_task, register_agent
from autoresearch.db import Store
from autoresearch.models import Task


def test_assign_task_matches_capability(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    register_agent(store, "code_agent", "codex", ["coding", "experiment"], project_id="proj_1")
    store.upsert_task(Task(id="task_1", project_id="proj_1", type="coding", title="Fix bug"))

    assignment = assign_task(store, "task_1")

    assert assignment.agent_id == "code_agent"
    assert store.get_task("task_1").status == "running"
```

**Step 2: Run test and verify failure**

Run:

```bash
python -m pytest tests/test_agents.py -v
```

Expected: FAIL because registry and assignment do not exist.

**Step 3: Implement minimal registry**

Add `capabilities TEXT NOT NULL DEFAULT '[]'` to the `agents` schema if this is still early enough. If migrations are needed, add `Store.initialize()` logic to ensure the column exists.

`src/autoresearch/agents.py`:

```python
from __future__ import annotations

from dataclasses import dataclass

from autoresearch.db import Store
from autoresearch.models import Agent


@dataclass(frozen=True)
class Assignment:
    task_id: str
    agent_id: str


def register_agent(store: Store, agent_id: str, runner: str, capabilities: list[str], project_id: str | None = None) -> Agent:
    agent = Agent(id=agent_id, runner=runner, status="idle", project_id=project_id)
    store.upsert_agent(agent, capabilities=capabilities)
    return agent


def assign_task(store: Store, task_id: str) -> Assignment:
    task = store.get_task(task_id)
    if task is None:
        raise ValueError(f"Unknown task: {task_id}")
    agent = store.find_idle_agent(task.project_id, task.type)
    if agent is None:
        raise ValueError(f"No idle agent for task type: {task.type}")
    store.update_task_status(task.id, "running")
    store.update_agent_status(agent.id, "running")
    return Assignment(task_id=task.id, agent_id=agent.id)
```

Add CLI:

```bash
autoresearch agent list
autoresearch agent send AGENT_ID --message "..."
autoresearch agent stop AGENT_ID
```

`agent send` appends to `.autoresearch/agents/<agent_id>/inbox.md` for the agent's project.

**Step 4: Run tests**

Run:

```bash
python -m pytest tests/test_agents.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/autoresearch/db.py src/autoresearch/agents.py src/autoresearch/cli.py tests/test_agents.py
git commit -m "feat: register and assign agents"
```

## Task 9: Remote Read-Only Helpers

**Files:**
- Create: `src/autoresearch/remote.py`
- Create: `tests/test_remote.py`
- Modify: `src/autoresearch/cli.py`

**Step 1: Write failing SSH command builder tests**

```python
from autoresearch.remote import RemoteProfile, build_ssh_command


def test_build_ssh_command_uses_profile():
    profile = RemoteProfile(host="server", user="lh", port=20962, workdir="/home/lh/project")

    command = build_ssh_command(profile, ["pwd"])

    assert command == ["ssh", "-p", "20962", "lh@server", "cd /home/lh/project && pwd"]
```

**Step 2: Run test and verify failure**

Run:

```bash
python -m pytest tests/test_remote.py -v
```

Expected: FAIL because remote module does not exist.

**Step 3: Implement command builder and read-only runner**

`src/autoresearch/remote.py`:

```python
from __future__ import annotations

import shlex
import subprocess
from dataclasses import dataclass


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


def run_read_only(profile: RemoteProfile, command: list[str], timeout: int = 30) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        build_ssh_command(profile, command),
        check=False,
        text=True,
        capture_output=True,
        timeout=timeout,
    )
```

CLI:

```bash
autoresearch remote status --project /path
autoresearch remote tail --project /path --log remote/path
```

For this task, implement config loading from `.autoresearch/project.yaml` if `remote.default` exists. If no remote is configured, print a clear error and return non-zero.

**Step 4: Run tests**

Run:

```bash
python -m pytest tests/test_remote.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/autoresearch/remote.py src/autoresearch/cli.py tests/test_remote.py
git commit -m "feat: add remote read-only helpers"
```

## Task 10: Monitor Records and Checks

**Files:**
- Modify: `src/autoresearch/models.py`
- Modify: `src/autoresearch/db.py`
- Create: `src/autoresearch/monitors.py`
- Create: `tests/test_monitors.py`

**Step 1: Write failing monitor tests**

```python
from pathlib import Path

from autoresearch.db import Store
from autoresearch.monitors import create_monitor, evaluate_output


def test_create_monitor_defaults_to_active(tmp_path: Path):
    store = Store(tmp_path / "control.sqlite")
    store.initialize()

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
```

**Step 2: Run tests and verify failure**

Run:

```bash
python -m pytest tests/test_monitors.py -v
```

Expected: FAIL because monitor functions do not exist.

**Step 3: Implement monitor model and persistence**

Add `Monitor` dataclass to `models.py`.

`src/autoresearch/monitors.py`:

```python
from __future__ import annotations

from uuid import uuid4

from autoresearch.db import Store
from autoresearch.models import Monitor


def create_monitor(
    store: Store,
    project_id: str,
    task_id: str | None,
    remote_profile: str | None,
    check_command: str,
    interval_seconds: int,
    failure_pattern: str | None = None,
    success_pattern: str | None = None,
) -> Monitor:
    monitor = Monitor(
        id=f"mon_{uuid4().hex[:12]}",
        project_id=project_id,
        task_id=task_id,
        remote_profile=remote_profile,
        check_command=check_command,
        interval_seconds=interval_seconds,
        failure_pattern=failure_pattern,
        success_pattern=success_pattern,
        last_seen=None,
        status="active",
    )
    store.upsert_monitor(monitor)
    return monitor


def evaluate_output(output: str, failure_pattern: str | None, success_pattern: str | None) -> str:
    if failure_pattern and failure_pattern in output:
        return "failed"
    if success_pattern and success_pattern in output:
        return "succeeded"
    return "active"
```

Add store methods:

```python
def upsert_monitor(self, monitor: Monitor) -> None: ...
def get_monitor(self, monitor_id: str) -> Monitor | None: ...
def list_active_monitors(self) -> list[Monitor]: ...
```

**Step 4: Run tests**

Run:

```bash
python -m pytest tests/test_monitors.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/autoresearch/models.py src/autoresearch/db.py src/autoresearch/monitors.py tests/test_monitors.py
git commit -m "feat: track remote monitors"
```

## Task 11: Scheduler Tick

**Files:**
- Create: `src/autoresearch/scheduler.py`
- Modify: `src/autoresearch/cli.py`
- Create: `tests/test_scheduler.py`

**Step 1: Write failing scheduler tick test**

```python
from pathlib import Path

from autoresearch.db import Store
from autoresearch.models import Project, Task
from autoresearch.scheduler import scheduler_tick


def test_scheduler_tick_assigns_new_task_and_writes_status(tmp_path: Path):
    project_dir = tmp_path / "paper"
    mirror = project_dir / ".autoresearch"
    (mirror / "tasks").mkdir(parents=True)
    (mirror / "memory").mkdir(parents=True)
    store = Store(tmp_path / "control.sqlite")
    store.initialize()
    project = Project(id="proj_1", name="Paper", path=str(project_dir))
    store.upsert_project(project)
    store.upsert_task(Task(id="task_1", project_id="proj_1", type="summary", title="Summarize status"))

    scheduler_tick(store)

    assert (mirror / "status.md").exists()
    assert "task_1" in (mirror / "status.md").read_text(encoding="utf-8")
```

**Step 2: Run test and verify failure**

Run:

```bash
python -m pytest tests/test_scheduler.py -v
```

Expected: FAIL because scheduler does not exist.

**Step 3: Implement one deterministic scheduler tick**

`src/autoresearch/scheduler.py`:

```python
from __future__ import annotations

from pathlib import Path

from autoresearch.db import Store
from autoresearch.inbox import parse_inbox_commands
from autoresearch.mirror import render_project_status


def scheduler_tick(store: Store) -> None:
    for project in store.list_projects():
        _handle_project_inbox(store, project.id, Path(project.path) / ".autoresearch" / "inbox.md")
        tasks = store.list_tasks(project.id)
        approvals = store.list_approvals(project.id)
        status = render_project_status(project, tasks, approvals)
        status_path = Path(project.path) / ".autoresearch" / "status.md"
        status_path.parent.mkdir(parents=True, exist_ok=True)
        status_path.write_text(status, encoding="utf-8")


def _handle_project_inbox(store: Store, project_id: str, inbox_path: Path) -> None:
    if not inbox_path.exists():
        return
    for command in parse_inbox_commands(inbox_path.read_text(encoding="utf-8")):
        if command["type"] == "pause_project":
            store.update_project_status(project_id, "paused")
        elif command["type"] == "resume_project":
            store.update_project_status(project_id, "active")
        elif command["type"] == "stop_task":
            store.update_task_status(command["id"], "cancelled")
        elif command["type"] == "stop_agent":
            store.update_agent_status(command["id"], "stopped")
```

Add CLI:

```bash
autoresearch tick
autoresearch start --interval 60
```

For `start`, implement a simple loop that calls `scheduler_tick` and sleeps. Keep `tick` for tests and manual operation.

**Step 4: Run tests**

Run:

```bash
python -m pytest tests/test_scheduler.py tests/test_inbox.py tests/test_mirror.py -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add src/autoresearch/scheduler.py src/autoresearch/cli.py tests/test_scheduler.py
git commit -m "feat: add scheduler tick"
```

## Task 12: End-to-End Smoke Test and Documentation

**Files:**
- Create: `tests/test_e2e_smoke.py`
- Modify: `README.md`

**Step 1: Write end-to-end smoke test**

```python
from pathlib import Path

from autoresearch.approvals import create_approval
from autoresearch.db import Store
from autoresearch.project import init_project
from autoresearch.scheduler import scheduler_tick
from autoresearch.tasks import create_task


def test_project_task_approval_status_flow(tmp_path: Path):
    store = Store(tmp_path / "data" / "control.sqlite")
    store.initialize()
    project = init_project(tmp_path / "paper", "Paper", store)
    task = create_task(store, project.id, "experiment", "Run small experiment")
    approval = create_approval(
        store,
        project_id=project.id,
        task_id=task.id,
        agent_id="code_agent",
        risk="high",
        action="run_remote_command",
        summary="Run remote experiment",
    )

    scheduler_tick(store)

    status = Path(project.path, ".autoresearch", "status.md").read_text(encoding="utf-8")
    assert task.id in status
    assert approval.id in status
    assert "Run remote experiment" in status
```

**Step 2: Run test and verify any gaps**

Run:

```bash
python -m pytest tests/test_e2e_smoke.py -v
```

Expected: PASS after previous tasks. If it fails, fix the smallest missing integration behavior.

**Step 3: Update README**

Add:

````markdown
## Quick Start

```bash
python -m pip install -e ".[dev]"
autoresearch init-project /path/to/project --name NAME
autoresearch task create --project /path/to/project --type summary --title "Summarize current status"
autoresearch tick
autoresearch status --project /path/to/project
```

## Approval Flow

High-risk actions create pending approvals. Review them with:

```bash
autoresearch approvals list --project /path/to/project
autoresearch approvals show APPROVAL_ID
autoresearch approvals approve APPROVAL_ID
autoresearch approvals reject APPROVAL_ID --reason "Reason"
```
````

**Step 4: Run full test suite**

Run:

```bash
python -m pytest -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add tests/test_e2e_smoke.py README.md
git commit -m "test: add end-to-end control plane smoke test"
```

## Task 13: Manual Verification Script

**Files:**
- Create: `scripts/smoke.sh`

**Step 1: Create a failing manual expectation**

Before writing the script, manually run:

```bash
autoresearch --help
```

Expected before install: command may not exist. This confirms the script should either set `PYTHONPATH=src python -m autoresearch.cli` or document editable install.

**Step 2: Add smoke script**

`scripts/smoke.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP_PROJECT="${TMPDIR:-/tmp}/autoresearch-smoke-project"
DB="${TMPDIR:-/tmp}/autoresearch-smoke/control.sqlite"

rm -rf "$TMP_PROJECT" "$(dirname "$DB")"
mkdir -p "$(dirname "$DB")"

cd "$ROOT"
PYTHONPATH=src python -m autoresearch.cli --db "$DB" init-project "$TMP_PROJECT" --name Smoke
PYTHONPATH=src python -m autoresearch.cli --db "$DB" task create --project "$TMP_PROJECT" --type summary --title "Summarize smoke project"
PYTHONPATH=src python -m autoresearch.cli --db "$DB" tick
test -f "$TMP_PROJECT/.autoresearch/status.md"
grep -q "Summarize smoke project" "$TMP_PROJECT/.autoresearch/status.md"
```

**Step 3: Make executable and run**

Run:

```bash
chmod +x scripts/smoke.sh
scripts/smoke.sh
```

Expected: PASS with exit code 0.

**Step 4: Commit**

```bash
git add scripts/smoke.sh
git commit -m "test: add manual smoke script"
```

## Final Verification

Run:

```bash
python -m pytest -v
scripts/smoke.sh
git status --short
```

Expected:

- All tests pass.
- Smoke script exits 0.
- `git status --short` is clean.

## Execution Options

Plan complete and saved to `docs/plans/2026-04-28-autoresearch-control-plane-implementation.md`. Two execution options:

**1. Subagent-Driven (this session)** - Dispatch a fresh subagent per task, review between tasks, and iterate quickly.

**2. Parallel Session (separate)** - Open a new session with `superpowers:executing-plans`, then execute this plan with checkpoints.

Recommended: option 1 for the first implementation, because the repo is still small and frequent review will keep the control plane clean.
