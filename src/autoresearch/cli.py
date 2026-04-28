from __future__ import annotations

import argparse
from pathlib import Path

from autoresearch.db import Store
from autoresearch.project import init_project


def default_db_path() -> Path:
    return Path("data/control.sqlite")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="autoresearch")
    parser.add_argument("--db", default=str(default_db_path()))
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_project = subparsers.add_parser("init-project")
    init_project.add_argument("project_path")
    init_project.add_argument("--name", required=True)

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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
