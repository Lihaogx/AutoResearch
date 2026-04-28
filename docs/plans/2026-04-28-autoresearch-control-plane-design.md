# AutoResearch Control Plane Design

**Date:** 2026-04-28

**Goal:** Build a local research-assistant control plane that lets Codex, Claude Code, API agents, scripts, and remote SSH jobs cooperate on long-running academic research projects.

**Selected Approach:** A global local control plane plus per-project file mirrors. The global `autoresearch` repository owns scheduling, SQLite state, agent processes, approvals, notifications, and monitoring. Each research project owns a lightweight `.autoresearch/` directory with human-readable state, memory, inboxes, outboxes, task mirrors, and run summaries.

## User Requirements

The system should support complex academic research workflows, including idea generation, paper reading, code writing, experiment execution, and long-running monitoring. It should run on the current Mac, use remote servers over SSH for compute, and allow the user to interact through Codex App without requiring a separate external UI.

The first version should prioritize:

- Strong Codex-based research and coding ability over broad generic automation.
- Timely responses to new user instructions.
- Good memory across tasks and agents.
- Communication between agents through shared state and task events.
- Hierarchical memory management.
- Ability to stop bad plans and adjust ongoing work.
- Per-agent communication.
- Semi-automatic execution: low-risk actions run automatically, high-risk actions require approval.

## Architecture

The system has three layers.

### Global Control Layer

The global `autoresearch` repository runs on the Mac and provides:

- A persistent scheduler.
- SQLite-backed task, agent, event, approval, heartbeat, and monitor state.
- CLI commands for project setup, task creation, agent messaging, approvals, status, remote checks, and shutdown.
- Agent process management.
- macOS approval notifications.
- Remote execution wrappers over SSH.
- Status and memory synchronization into project files.

Codex App remains the primary user interface. The control plane gives Codex stable files and commands to inspect, summarize, approve, reject, stop, and redirect work.

### Project Work Layer

Each research project has a `.autoresearch/` directory. It mirrors key state in Markdown, YAML, and JSONL so the user and Codex can inspect or edit it directly.

Project files are not the only source of truth. They are the readable and editable mirror for the project. SQLite stores task and process state. Markdown files store memory, decisions, and current summaries.

### Execution Layer

Agents can be backed by:

- Codex CLI or Codex App workflows.
- Claude Code.
- API model calls.
- Local scripts.
- Remote SSH commands.

Remote compute runs on servers already reachable by SSH keys. The Mac orchestrates work, monitors logs and process state, collects results, and writes summaries.

## Global Repository Layout

```text
autoresearch/
  pyproject.toml
  README.md
  config/
    agents.yaml
    policy.yaml
  data/
    control.sqlite
  logs/
  src/autoresearch/
    cli.py
    scheduler.py
    db.py
    models.py
    project.py
    agents/
    runners/
    memory/
    approvals/
    remote/
  docs/
    plans/
```

## Project Mirror Layout

```text
some-research-project/
  .autoresearch/
    project.yaml
    inbox.md
    status.md
    memory/
      profile.md
      decisions.md
      working_summary.md
      long_term.md
    agents/
      idea_agent/
        inbox.md
        outbox.md
        state.md
        log.jsonl
      code_agent/
        inbox.md
        outbox.md
        state.md
        log.jsonl
    tasks/
      open.jsonl
      done.jsonl
      approvals.jsonl
    approvals/
      pending/
      resolved/
    runs/
      latest.md
      YYYY-MM-DD-run-id.md
```

## State Ownership

SQLite is authoritative for:

- Project registration.
- Task state.
- Agent state.
- Approval state.
- Heartbeats.
- Monitor state.
- Event logs.

Markdown files are authoritative for:

- Project-level research memory.
- User-written instructions.
- Working summaries.
- Decisions.
- Stable long-term context.

The scheduler periodically synchronizes SQLite state into readable project files:

- `.autoresearch/status.md`
- `.autoresearch/tasks/open.jsonl`
- `.autoresearch/tasks/done.jsonl`
- `.autoresearch/tasks/approvals.jsonl`
- `.autoresearch/agents/<agent_id>/state.md`
- `.autoresearch/runs/latest.md`

The scheduler also reads user-written inbox files and converts new entries into task messages, agent messages, approvals, or stop/pause operations.

## Task Lifecycle

All work enters a unified task queue. Research ideas, literature reading, code edits, experiments, monitoring, summaries, and operations are task types in the same lifecycle.

Task states:

```text
new -> triaged -> planned -> waiting_approval -> running -> blocked
                                      |              |
                                      v              v
                                   approved       succeeded
                                      |
                                      v
                                    running -> failed / cancelled
```

Core task types:

- `idea`: build research questions, hypotheses, novelty claims, and contribution points.
- `literature`: read materials, summarize papers, and generate related-work context.
- `coding`: modify code, write scripts, fix bugs, and prepare experiments.
- `experiment`: run remote experiments and collect results.
- `monitor`: watch long-running processes, logs, metrics, and failure patterns.
- `summary`: write periodic progress reports for Codex and the user.
- `ops`: stop, pause, restart, synchronize, or inspect system state.

## Agent Lifecycle

Agents are registered with capability tags, runner type, risk level, and project scope.

Example:

```yaml
id: code_agent
runner: codex
capabilities:
  - coding
  - experiment
  - monitor
risk_level: medium
project_scope: /path/to/project
```

Agent states:

```text
registered -> idle -> assigned -> running -> waiting_user -> idle
                                 -> blocked
                                 -> failed
                                 -> stopped
```

The first scheduler should use simple routing:

- Match task type to agent capabilities.
- Respect project scope.
- Allow low-risk actions automatically.
- Route high-risk actions through approval.
- Keep each agent's next step visible in `state.md`.
- Let user instructions override stale agent plans.

## Hierarchical Memory

The memory model has four layers.

### Event Memory

Stored in SQLite events and agent `log.jsonl` files.

This records factual history: task creation, agent startup, command execution, remote log snippets, errors, approvals, user messages, and cancellations. It is useful for audit and debugging but should not be fed wholesale into agents.

### Working Memory

Stored in `memory/working_summary.md`.

This summarizes the last one to three days of work: current objective, recent results, active blockers, pending approvals, and next steps. Codex should read this first when resuming a project.

### Decision Memory

Stored in `memory/decisions.md`.

This records durable choices: selected research direction, excluded approaches, accepted experimental settings, writing position, user preferences, and safety boundaries. Each item should include a date and source.

### Long-Term Memory

Stored in `memory/long_term.md`, with optional future indexing.

This records stable project background: research goal, datasets, server paths, code structure, important materials, prior results, and manuscript direction. It should change less frequently than working memory.

## Memory Update Rules

- Every completed task must produce a short summary in the agent outbox.
- A summary agent or scheduler pass compresses events into `working_summary.md`.
- Only durable conclusions and user preferences go into `decisions.md`.
- `long_term.md` is updated when project goals, data, infrastructure, or stable methods change.
- Codex should normally read `status.md`, then `working_summary.md`, then `decisions.md`, then active task and agent outboxes.

## Approval Model

The first version uses semi-automatic execution.

Low-risk actions may run automatically:

- Read project files.
- Summarize logs.
- Update memory.
- Draft plans.
- Check remote process state.
- Pull read-only run results.
- Scan logs for errors.
- Create approval requests.

High-risk actions require approval:

- Modify project code.
- Create git commits.
- Start long-running remote jobs.
- Kill remote processes.
- Delete or overwrite data.
- Install dependencies.
- Rerun expensive experiments.
- Call high-cost APIs.
- Change research direction or experiment design.

Approval requests are mirrored in:

```text
.autoresearch/tasks/approvals.jsonl
.autoresearch/approvals/pending/<approval_id>.md
```

Example approval:

```json
{
  "approval_id": "appr_20260428_001",
  "task_id": "task_20260428_001",
  "agent_id": "code_agent",
  "risk": "high",
  "action": "run_remote_command",
  "summary": "Start a 12-hour training run on the remote server",
  "command": "ssh ...",
  "reason": "Validate whether the new feature improves performance",
  "status": "pending"
}
```

The user or Codex can approve, reject, or request revision.

## Approval Notifications

Pending approvals must be visible without an external UI.

The first version should provide:

- A `Pending Approvals` section at the top of `.autoresearch/status.md`.
- CLI approval commands.
- macOS notifications for new high-risk approvals.
- Repeat reminders after a configured interval.
- Stale approval marking after a configured age.

Suggested config:

```yaml
approvals:
  notify:
    macos: true
    repeat_after_minutes: 30
    stale_after_hours: 4
  default_expiry_hours: 24
```

Expected Codex-facing commands:

```bash
autoresearch approvals list --project /path/to/project
autoresearch approvals show appr_20260428_001
autoresearch approvals approve appr_20260428_001
autoresearch approvals reject appr_20260428_001 --reason "Run a small sample first"
```

## Stop, Pause, and Immediate Adjustment

User instructions have priority over old plans.

Inbox commands:

```text
STOP task:<id>
STOP agent:<id>
PAUSE project
RESUME project
```

The scheduler scans project and agent inboxes and handles stop or pause commands before normal task assignment.

When stopped:

- The task moves to `cancelled` or `waiting_user`.
- The agent writes a stop summary.
- The summary records current state, changed files, remote processes, and possible cleanup needs.
- The project status is updated immediately.

## Remote Execution

Remote server profiles live in project config rather than code.

Example:

```yaml
remote:
  default:
    host: my-server
    user: lh
    port: 20962
    workdir: /home/lh/projects/PH_IDEA
    python: /home/lh/miniconda3/envs/research/bin/python
```

Remote actions go through control-plane commands:

```bash
autoresearch remote run --project /path/to/project --profile default -- command...
autoresearch remote status --project /path/to/project --profile default
autoresearch remote tail --project /path/to/project --profile default --log path
```

Read-only remote checks can be automatic. High-risk actions such as starting long jobs, killing processes, deleting files, installing dependencies, or launching costly experiments require approval.

## Monitoring

Long-running jobs register monitors with:

- `monitor_id`
- `project_id`
- `task_id`
- `remote_profile`
- `check_command`
- `interval_seconds`
- `failure_pattern`
- `success_pattern`
- `last_seen`
- `status`

The scheduler checks:

- Whether the remote process is alive.
- Whether logs contain traceback, OOM, fatal errors, or configured failure patterns.
- Whether metrics files are updating.
- Whether output has stalled.
- Whether success patterns have appeared.

Monitoring writes to SQLite events and updates:

- `.autoresearch/runs/latest.md`
- `.autoresearch/status.md`
- `.autoresearch/agents/<agent_id>/outbox.md`

## First-Version CLI

The first version should expose:

```bash
autoresearch init
autoresearch init-project /path/to/project --name NAME

autoresearch start
autoresearch stop
autoresearch status
autoresearch status --project /path/to/project

autoresearch task create --project /path/to/project --type coding --title "..."
autoresearch task list --project /path/to/project
autoresearch task show TASK_ID
autoresearch task cancel TASK_ID

autoresearch agent list
autoresearch agent send AGENT_ID --message "..."
autoresearch agent stop AGENT_ID

autoresearch approvals list --project /path/to/project
autoresearch approvals show APPROVAL_ID
autoresearch approvals approve APPROVAL_ID
autoresearch approvals reject APPROVAL_ID --reason "..."

autoresearch remote status --project /path/to/project
autoresearch remote tail --project /path/to/project --log remote/path
```

## First-Version Success Criteria

The initial implementation is successful when it can:

- Initialize the global repository.
- Register a project and create its `.autoresearch/` mirror.
- Create and list tasks.
- Register simple agents.
- Write project status and memory files.
- Create approval requests for high-risk actions.
- Notify the user about approvals with macOS notifications.
- Approve or reject actions through CLI.
- Route low-risk tasks to available agents.
- Pause and stop tasks or agents.
- Monitor a remote command or log through SSH.
- Generate concise project status summaries for Codex.

## Non-Goals For The First Version

- External web UI.
- Full autonomous research planning without user checkpoints.
- Complex multi-agent negotiation.
- Vector database or embedding memory.
- Cloud deployment.
- Mobile notifications.
- Fine-grained permission systems beyond the local policy file.
- Perfect generalization across all possible project structures.

## Design Rationale

This design keeps Codex as the main reasoning interface and adds the missing infrastructure around it: persistence, scheduling, memory, approvals, monitoring, and agent communication. It avoids building a heavy UI or over-general autonomous framework before the core local workflow is reliable.

The project mirror is deliberately transparent. If the scheduler fails, the user can still inspect `.autoresearch/` files, understand what happened, and continue through Codex or the terminal.
