# AutoResearch Advanced Roadmap

**Date:** 2026-04-29

**Goal:** Grow AutoResearch from a transparent local control-plane skeleton into a 24-hour research assistant that can accept user instructions, dispatch Codex/Claude/API-backed agents, monitor remote work, maintain layered memory, and ask for approval before risky actions.

## Current Baseline

Implemented:

- Python package and `autoresearch` CLI.
- SQLite project, task, agent, approval, event, and monitor schema.
- Per-project `.autoresearch/` mirror initialization.
- Task create/list and project status rendering.
- Approval create/approve/reject flow with pending mirrors and macOS notification hook.
- Agent registration and capability-based task assignment at the state level.
- Project inbox control commands: stop task, stop agent, pause, resume.
- Read-only remote SSH helpers: status and tail.
- Basic monitor evaluation from configured success/failure patterns.
- Scheduler tick/loop that processes project inboxes, assigns tasks, evaluates monitors, writes status and task mirrors.
- Test suite and smoke script.

Missing:

- Actual agent runner execution.
- Durable event logging in the main flows.
- Automatic agent outbox/state/log mirror updates.
- Working-summary and decision-memory updates.
- CLI for agent registration and task show/cancel.
- Background daemon management.
- Approval reminders, stale marking, and approved-action execution.
- Rich remote job lifecycle: run, monitor process, stop, sync results.

## Milestone 1: Agent Runner Minimal Closure

Outcome: a task can move from `new` to `running` to `succeeded` or `failed` through a runner abstraction. The result is written to SQLite state, `.autoresearch/agents/<agent>/outbox.md`, `.autoresearch/agents/<agent>/state.md`, `.autoresearch/agents/<agent>/log.jsonl`, and `.autoresearch/memory/working_summary.md`.

Scope:

- Runner registry with a safe local `echo` runner for tests and dry-runs.
- CLI `agent register`.
- Scheduler executes one runnable task per tick for agents with supported runners.
- Event logging for assignment, runner start, runner success/failure, and user control commands.
- Memory update helper that appends concise completed-task summaries to working memory.

Non-scope:

- Real Codex/Claude process launch.
- Remote write/run actions.
- Long-running async subprocess supervision.

## Milestone 2: Codex And Claude Runner Adapters

Outcome: agents with `runner=codex` or `runner=claude` can be invoked through configured shell commands, receive a structured prompt, and write results back through the same runner result contract.

Key work:

- Runner command config in `.autoresearch/project.yaml` and optional global config.
- Prompt builder that reads status, working summary, decisions, task details, and agent inbox.
- Sandboxed subprocess execution with timeout.
- Output capture and truncation policy.
- Failure classification and retry/manual-intervention state.

## Milestone 3: Approval Execution Pipeline

Outcome: high-risk proposed actions become approval records, approval execution is explicit and audited, and reminders keep the user aware.

Key work:

- Approval expiry/stale fields and reminder timestamps.
- Repeat macOS reminders.
- Resolved approval mirror archive.
- Approved action executor for a narrow allowlist.
- CLI `approvals execute APPROVAL_ID`.

## Milestone 4: Remote Job Lifecycle

Outcome: remote jobs can be proposed, approved, started, monitored, stopped, and summarized.

Key work:

- `remote run` creates approval unless read-only.
- Approved remote command launch with remote job id.
- Monitor default failure patterns: traceback, OOM, fatal, killed, no space left.
- Process-alive checks and metrics-file freshness checks.
- Result sync command with read-only defaults and approval for overwrites.

## Milestone 5: Memory System

Outcome: Codex can resume any project by reading a compact, current, layered memory state.

Key work:

- Event query API.
- Working-summary compaction after task completion.
- Decision capture command and durable memory update rules.
- Long-term profile updates for stable infrastructure and research facts.
- Memory linting to keep summaries concise.

## Milestone 6: Daemon And Reliability

Outcome: AutoResearch runs continuously on the Mac with predictable lifecycle and observable logs.

Key work:

- `autoresearch daemon install/start/stop/status`.
- launchctl plist generation.
- Single-instance lock.
- Structured log files under `logs/`.
- Health check and scheduler heartbeat.

## Milestone 7: Research Workflow Specialization

Outcome: project types can define standard agents, task templates, and memory prompts.

Key work:

- Templates for idea generation, literature review, coding, experiment monitoring, rebuttal writing.
- Project bootstrap profiles.
- Agent capability presets.
- Paper/material ingestion helpers.
