from __future__ import annotations

import argparse
import sys
from pathlib import Path

from autoresearch.agents import register_agent
from autoresearch.approvals import approve, reject
from autoresearch.db import Store
from autoresearch.mirror import render_project_status
from autoresearch.models import Project
from autoresearch.project import init_project
from autoresearch.remote import build_remote_tail_command, load_remote_profile, run_read_only
from autoresearch.scheduler import scheduler_loop, scheduler_tick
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
    status.add_argument("--project", required=True)

    task = subparsers.add_parser("task")
    task_subparsers = task.add_subparsers(dest="task_command", required=True)
    task_create = task_subparsers.add_parser("create")
    task_create.add_argument("--project", required=True)
    task_create.add_argument("--type", required=True)
    task_create.add_argument("--title", required=True)
    task_list = task_subparsers.add_parser("list")
    task_list.add_argument("--project", required=True)

    approvals = subparsers.add_parser("approvals")
    approvals_subparsers = approvals.add_subparsers(dest="approvals_command", required=True)
    approvals_list = approvals_subparsers.add_parser("list")
    approvals_list.add_argument("--project", required=True)
    approvals_show = approvals_subparsers.add_parser("show")
    approvals_show.add_argument("approval_id")
    approvals_approve = approvals_subparsers.add_parser("approve")
    approvals_approve.add_argument("approval_id")
    approvals_reject = approvals_subparsers.add_parser("reject")
    approvals_reject.add_argument("approval_id")
    approvals_reject.add_argument("--reason", required=True)

    agent = subparsers.add_parser("agent")
    agent_subparsers = agent.add_subparsers(dest="agent_command", required=True)
    agent_register = agent_subparsers.add_parser("register")
    agent_register.add_argument("agent_id")
    agent_register.add_argument("--runner", required=True)
    agent_register.add_argument("--capability", action="append", required=True)
    agent_register.add_argument("--project")
    agent_subparsers.add_parser("list")
    agent_send = agent_subparsers.add_parser("send")
    agent_send.add_argument("agent_id")
    agent_send.add_argument("--message", required=True)
    agent_stop = agent_subparsers.add_parser("stop")
    agent_stop.add_argument("agent_id")

    remote = subparsers.add_parser("remote")
    remote_subparsers = remote.add_subparsers(dest="remote_command", required=True)
    remote_status = remote_subparsers.add_parser("status")
    remote_status.add_argument("--project", required=True)
    remote_status.add_argument("--profile", default="default")
    remote_tail = remote_subparsers.add_parser("tail")
    remote_tail.add_argument("--project", required=True)
    remote_tail.add_argument("--profile", default="default")
    remote_tail.add_argument("--log", required=True)

    subparsers.add_parser("tick")
    start = subparsers.add_parser("start")
    start.add_argument("--interval", type=int, default=60)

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
    if args.command == "approvals":
        if args.approvals_command == "list":
            project = _require_project(store, args.project)
            for approval in store.list_approvals(project.id):
                print(f"{approval.id}\t{approval.status}\t{approval.risk}\t{approval.action}\t{approval.summary}")
            return 0
        if args.approvals_command == "show":
            approval = _require_approval(store, args.approval_id)
            print(f"ID: {approval.id}")
            print(f"Status: {approval.status}")
            print(f"Risk: {approval.risk}")
            print(f"Action: {approval.action}")
            print(f"Summary: {approval.summary}")
            if approval.command:
                print(f"Command: {approval.command}")
            if approval.reason:
                print(f"Reason: {approval.reason}")
            return 0
        if args.approvals_command == "approve":
            approval = _mutate_approval(lambda: approve(store, args.approval_id))
            print(f"Approved {approval.id}")
            return 0
        if args.approvals_command == "reject":
            approval = _mutate_approval(lambda: reject(store, args.approval_id, args.reason))
            print(f"Rejected {approval.id}")
            return 0
    if args.command == "agent":
        if args.agent_command == "register":
            project_id = None
            if args.project:
                project_id = _require_project(store, args.project).id
            agent = register_agent(store, args.agent_id, args.runner, args.capability, project_id=project_id)
            print(f"Registered agent {agent.id}")
            return 0
        if args.agent_command == "list":
            for agent in store.list_agents():
                print(f"{agent.id}\t{agent.status}\t{agent.runner}\t{agent.project_id or ''}")
            return 0
        if args.agent_command == "send":
            agent = _require_agent(store, args.agent_id)
            project = _project_for_agent(store, agent)
            inbox = Path(project.path) / ".autoresearch" / "agents" / agent.id / "inbox.md"
            inbox.parent.mkdir(parents=True, exist_ok=True)
            with inbox.open("a", encoding="utf-8") as handle:
                handle.write(f"\n{args.message}\n")
            print(f"Sent message to {agent.id}")
            return 0
        if args.agent_command == "stop":
            _require_agent(store, args.agent_id)
            store.update_agent_status(args.agent_id, "stopped")
            print(f"Stopped {args.agent_id}")
            return 0
    if args.command == "remote":
        profile = _load_remote_profile(args.project, args.profile)
        if args.remote_command == "status":
            result = run_read_only(profile, ["pwd"])
            print(result.stdout, end="")
            if result.stderr:
                print(result.stderr, end="", file=sys.stderr)
            return result.returncode
        if args.remote_command == "tail":
            result = run_read_only(profile, build_remote_tail_command(args.log))
            print(result.stdout, end="")
            if result.stderr:
                print(result.stderr, end="", file=sys.stderr)
            return result.returncode
    if args.command == "tick":
        scheduler_tick(store)
        return 0
    if args.command == "start":
        scheduler_loop(store, args.interval)
        return 0
    return 0


def _require_project(store: Store, project_path: str) -> Project:
    project = store.get_project_by_path(project_path)
    if project is None:
        raise SystemExit(f"Unknown project: {project_path}")
    return project


def _require_approval(store: Store, approval_id: str):
    approval = store.get_approval(approval_id)
    if approval is None:
        raise SystemExit(f"Unknown approval: {approval_id}")
    return approval


def _require_agent(store: Store, agent_id: str):
    agent = store.get_agent(agent_id)
    if agent is None:
        raise SystemExit(f"Unknown agent: {agent_id}")
    return agent


def _project_for_agent(store: Store, agent) -> Project:
    if agent.project_id is None:
        raise SystemExit(f"Agent has no project scope: {agent.id}")
    project = store.get_project(agent.project_id)
    if project is None:
        raise SystemExit(f"Unknown project for agent: {agent.id}")
    return project


def _mutate_approval(action):
    try:
        return action()
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc


def _load_remote_profile(project_path: str, profile_name: str = "default"):
    try:
        return load_remote_profile(project_path, profile_name)
    except (FileNotFoundError, KeyError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    raise SystemExit(main())
