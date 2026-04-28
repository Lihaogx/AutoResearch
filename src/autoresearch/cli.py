from __future__ import annotations

import argparse
from pathlib import Path

from autoresearch.db import Store
from autoresearch.mirror import render_project_status
from autoresearch.models import Project
from autoresearch.project import init_project
from autoresearch.tasks import create_task


def default_db_path() -> Path:
    return Path("data/control.sqlite")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="autoresearch")
    parser.add_argument("--db", default=str(default_db_path()))
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_project = subparsers.add_parser("init-project")
    init_project.add_argument("project_path")
    init_project.add_argument("--name", required=True)

    status = subparsers.add_parser("status")
    status.add_argument("--project")

    task = subparsers.add_parser("task")
    task_subparsers = task.add_subparsers(dest="task_command", required=True)
    task_create = task_subparsers.add_parser("create")
    task_create.add_argument("--project", required=True)
    task_create.add_argument("--type", required=True)
    task_create.add_argument("--title", required=True)
    task_list = task_subparsers.add_parser("list")
    task_list.add_argument("--project", required=True)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    store = Store(args.db)
    store.initialize()
    if args.command == "init-project":
        project = init_project(args.project_path, args.name, store)
        print(f"Initialized project {project.name} ({project.id})")
        return 0
    if args.command == "status":
        if args.project is None:
            print("AutoResearch control plane")
            return 0
        project = _require_project(store, args.project)
        text = render_project_status(
            project,
            store.list_tasks(project.id),
            store.list_approvals(project.id),
        )
        print(text, end="")
        return 0
    if args.command == "task":
        project = _require_project(store, args.project)
        if args.task_command == "create":
            task = create_task(store, project.id, args.type, args.title)
            print(f"Created task {task.id}")
            return 0
        if args.task_command == "list":
            for task in store.list_tasks(project.id):
                print(f"{task.id}\t{task.status}\t{task.type}\t{task.title}")
            return 0
    return 0


def _require_project(store: Store, project_path: str) -> Project:
    project = store.get_project_by_path(project_path)
    if project is None:
        raise SystemExit(f"Unknown project: {project_path}")
    return project


if __name__ == "__main__":
    raise SystemExit(main())
