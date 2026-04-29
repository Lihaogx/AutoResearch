from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from autoresearch.models import Agent, Approval, Monitor, Project, Task


SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  path TEXT NOT NULL UNIQUE,
  status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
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
  project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
  capabilities TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS approvals (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  task_id TEXT REFERENCES tasks(id) ON DELETE SET NULL,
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
  project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
  task_id TEXT REFERENCES tasks(id) ON DELETE SET NULL,
  agent_id TEXT,
  type TEXT NOT NULL,
  payload TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS monitors (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  task_id TEXT REFERENCES tasks(id) ON DELETE SET NULL,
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
        con.execute("PRAGMA foreign_keys = ON")
        return con

    def initialize(self) -> None:
        with self.connect() as con:
            con.executescript(SCHEMA)
            _ensure_column(con, "agents", "capabilities", "TEXT NOT NULL DEFAULT '[]'")

    def table_names(self) -> set[str]:
        with self.connect() as con:
            rows = con.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
                """
            ).fetchall()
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
        return _project_from_row(row)

    def get_project_by_path(self, project_path: str | Path) -> Project | None:
        path = str(Path(project_path).expanduser().resolve())
        with self.connect() as con:
            row = con.execute("SELECT * FROM projects WHERE path = ?", (path,)).fetchone()
        if row is None:
            return None
        return _project_from_row(row)

    def list_projects(self) -> list[Project]:
        with self.connect() as con:
            rows = con.execute("SELECT * FROM projects ORDER BY name, id").fetchall()
        return [_project_from_row(row) for row in rows]

    def upsert_task(self, task: Task) -> None:
        with self.connect() as con:
            con.execute(
                """
                INSERT INTO tasks (id, project_id, type, title, status)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                  project_id=excluded.project_id,
                  type=excluded.type,
                  title=excluded.title,
                  status=excluded.status,
                  updated_at=CURRENT_TIMESTAMP
                """,
                (task.id, task.project_id, task.type, task.title, task.status),
            )

    def get_task(self, task_id: str) -> Task | None:
        with self.connect() as con:
            row = con.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            return None
        return _task_from_row(row)

    def update_task_status(self, task_id: str, status: str) -> None:
        with self.connect() as con:
            con.execute(
                "UPDATE tasks SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (status, task_id),
            )

    def record_event(
        self,
        project_id: str | None,
        task_id: str | None,
        agent_id: str | None,
        event_type: str,
        payload: dict,
    ) -> None:
        with self.connect() as con:
            con.execute(
                """
                INSERT INTO events (project_id, task_id, agent_id, type, payload)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    project_id,
                    task_id,
                    agent_id,
                    event_type,
                    json.dumps(payload, ensure_ascii=False),
                ),
            )

    def list_events(self, project_id: str | None = None, limit: int | None = None) -> list[dict]:
        query = "SELECT * FROM events"
        params: list[str | int] = []
        if project_id is not None:
            query += " WHERE project_id = ?"
            params.append(project_id)
        query += " ORDER BY id"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        with self.connect() as con:
            rows = con.execute(query, params).fetchall()
        return [
            {
                "id": row["id"],
                "project_id": row["project_id"],
                "task_id": row["task_id"],
                "agent_id": row["agent_id"],
                "type": row["type"],
                "payload": json.loads(row["payload"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def list_tasks(self, project_id: str, statuses: tuple[str, ...] | None = None) -> list[Task]:
        query = "SELECT * FROM tasks WHERE project_id = ?"
        params: list[str] = [project_id]
        if statuses:
            placeholders = ", ".join("?" for _ in statuses)
            query += f" AND status IN ({placeholders})"
            params.extend(statuses)
        query += " ORDER BY created_at, id"
        with self.connect() as con:
            rows = con.execute(query, params).fetchall()
        return [_task_from_row(row) for row in rows]

    def list_approvals(self, project_id: str, status: str | None = None) -> list[Approval]:
        query = "SELECT * FROM approvals WHERE project_id = ?"
        params = [project_id]
        if status is not None:
            query += " AND status = ?"
            params.append(status)
        query += " ORDER BY created_at, id"
        with self.connect() as con:
            rows = con.execute(query, params).fetchall()
        return [_approval_from_row(row) for row in rows]

    def upsert_approval(self, approval: Approval) -> None:
        with self.connect() as con:
            con.execute(
                """
                INSERT INTO approvals (
                  id, project_id, task_id, agent_id, risk, action, summary,
                  command, reason, status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                  project_id=excluded.project_id,
                  task_id=excluded.task_id,
                  agent_id=excluded.agent_id,
                  risk=excluded.risk,
                  action=excluded.action,
                  summary=excluded.summary,
                  command=excluded.command,
                  reason=excluded.reason,
                  status=excluded.status,
                  updated_at=CURRENT_TIMESTAMP
                """,
                (
                    approval.id,
                    approval.project_id,
                    approval.task_id,
                    approval.agent_id,
                    approval.risk,
                    approval.action,
                    approval.summary,
                    approval.command,
                    approval.reason,
                    approval.status,
                ),
            )

    def get_approval(self, approval_id: str) -> Approval | None:
        with self.connect() as con:
            row = con.execute("SELECT * FROM approvals WHERE id = ?", (approval_id,)).fetchone()
        if row is None:
            return None
        return _approval_from_row(row)

    def update_agent_status(self, agent_id: str, status: str) -> None:
        with self.connect() as con:
            con.execute("UPDATE agents SET status = ? WHERE id = ?", (status, agent_id))

    def update_project_status(self, project_id: str, status: str) -> None:
        with self.connect() as con:
            con.execute("UPDATE projects SET status = ? WHERE id = ?", (status, project_id))

    def upsert_agent(self, agent: Agent, capabilities: list[str]) -> None:
        with self.connect() as con:
            con.execute(
                """
                INSERT INTO agents (id, runner, status, project_id, capabilities)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                  runner=excluded.runner,
                  status=excluded.status,
                  project_id=excluded.project_id,
                  capabilities=excluded.capabilities
                """,
                (
                    agent.id,
                    agent.runner,
                    agent.status,
                    agent.project_id,
                    json.dumps(capabilities),
                ),
            )

    def get_agent(self, agent_id: str) -> Agent | None:
        with self.connect() as con:
            row = con.execute("SELECT * FROM agents WHERE id = ?", (agent_id,)).fetchone()
        if row is None:
            return None
        return _agent_from_row(row)

    def list_agents(self) -> list[Agent]:
        with self.connect() as con:
            rows = con.execute("SELECT * FROM agents ORDER BY id").fetchall()
        return [_agent_from_row(row) for row in rows]

    def find_idle_agent(self, project_id: str, capability: str) -> Agent | None:
        with self.connect() as con:
            rows = con.execute(
                "SELECT * FROM agents WHERE status = ? AND (project_id = ? OR project_id IS NULL) ORDER BY id",
                ("idle", project_id),
            ).fetchall()
        for row in rows:
            if capability in json.loads(row["capabilities"] or "[]"):
                return _agent_from_row(row)
        return None

    def claim_idle_agent_for_task(self, task: Task) -> Agent | None:
        with self.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            rows = con.execute(
                "SELECT * FROM agents WHERE status = ? AND (project_id = ? OR project_id IS NULL) ORDER BY id",
                ("idle", task.project_id),
            ).fetchall()
            for row in rows:
                if task.type not in json.loads(row["capabilities"] or "[]"):
                    continue
                updated = con.execute(
                    """
                    UPDATE agents
                    SET status = ?, project_id = ?
                    WHERE id = ? AND status = ?
                    """,
                    ("running", task.project_id, row["id"], "idle"),
                )
                if updated.rowcount != 1:
                    continue
                con.execute(
                    "UPDATE tasks SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    ("running", task.id),
                )
                return Agent(
                    id=row["id"],
                    runner=row["runner"],
                    status="running",
                    project_id=task.project_id,
                )
        return None

    def upsert_monitor(self, monitor: Monitor) -> None:
        with self.connect() as con:
            con.execute(
                """
                INSERT INTO monitors (
                  id, project_id, task_id, remote_profile, check_command,
                  interval_seconds, failure_pattern, success_pattern,
                  last_seen, status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                  project_id=excluded.project_id,
                  task_id=excluded.task_id,
                  remote_profile=excluded.remote_profile,
                  check_command=excluded.check_command,
                  interval_seconds=excluded.interval_seconds,
                  failure_pattern=excluded.failure_pattern,
                  success_pattern=excluded.success_pattern,
                  last_seen=excluded.last_seen,
                  status=excluded.status
                """,
                (
                    monitor.id,
                    monitor.project_id,
                    monitor.task_id,
                    monitor.remote_profile,
                    monitor.check_command,
                    monitor.interval_seconds,
                    monitor.failure_pattern,
                    monitor.success_pattern,
                    monitor.last_seen,
                    monitor.status,
                ),
            )

    def get_monitor(self, monitor_id: str) -> Monitor | None:
        with self.connect() as con:
            row = con.execute("SELECT * FROM monitors WHERE id = ?", (monitor_id,)).fetchone()
        if row is None:
            return None
        return _monitor_from_row(row)

    def update_monitor_status(self, monitor_id: str, status: str, last_seen: str | None = None) -> None:
        with self.connect() as con:
            con.execute(
                "UPDATE monitors SET status = ?, last_seen = COALESCE(?, last_seen) WHERE id = ?",
                (status, last_seen, monitor_id),
            )

    def list_active_monitors(self) -> list[Monitor]:
        with self.connect() as con:
            rows = con.execute("SELECT * FROM monitors WHERE status = ? ORDER BY id", ("active",)).fetchall()
        return [_monitor_from_row(row) for row in rows]


def _project_from_row(row: sqlite3.Row) -> Project:
    return Project(id=row["id"], name=row["name"], path=row["path"], status=row["status"])


def _task_from_row(row: sqlite3.Row) -> Task:
    return Task(
        id=row["id"],
        project_id=row["project_id"],
        type=row["type"],
        title=row["title"],
        status=row["status"],
    )


def _approval_from_row(row: sqlite3.Row) -> Approval:
    return Approval(
        id=row["id"],
        project_id=row["project_id"],
        task_id=row["task_id"],
        agent_id=row["agent_id"],
        risk=row["risk"],
        action=row["action"],
        summary=row["summary"],
        command=row["command"],
        reason=row["reason"],
        status=row["status"],
    )


def _agent_from_row(row: sqlite3.Row) -> Agent:
    return Agent(
        id=row["id"],
        runner=row["runner"],
        status=row["status"],
        project_id=row["project_id"],
    )


def _monitor_from_row(row: sqlite3.Row) -> Monitor:
    return Monitor(
        id=row["id"],
        project_id=row["project_id"],
        task_id=row["task_id"],
        remote_profile=row["remote_profile"],
        check_command=row["check_command"],
        interval_seconds=row["interval_seconds"],
        failure_pattern=row["failure_pattern"],
        success_pattern=row["success_pattern"],
        last_seen=row["last_seen"],
        status=row["status"],
    )


def _ensure_column(con: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    rows = con.execute(f"PRAGMA table_info({table})").fetchall()
    if any(row["name"] == column for row in rows):
        return
    con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
