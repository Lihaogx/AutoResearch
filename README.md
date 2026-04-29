# AutoResearch

Local control plane for long-running research agents.

## Quick Start

```bash
python -m pip install -e ".[dev]"
autoresearch init-project /path/to/project --name NAME
autoresearch agent register echo_agent --runner echo --capability summary --project /path/to/project
autoresearch task create --project /path/to/project --type summary --title "Summarize current status"
autoresearch tick
autoresearch status --project /path/to/project
```

The built-in `echo` runner is a safe dry-run adapter. It does not call an external agent; it records a deterministic result from the task id, task type, task title, and agent id so scheduler wiring can be tested locally.

On each scheduler tick, AutoResearch assigns matching `new` tasks to idle agents and immediately executes that first runner loop. `echo` tasks complete as `succeeded`; `codex`, `claude`, and `api` agents are marked `blocked` until their adapters are configured.

For continuous local supervision:

```bash
autoresearch start --interval 60
```

## Approval Flow

High-risk actions create pending approvals, mirror them into the project folder, and trigger a best-effort macOS notification. Review them with:

```bash
autoresearch approvals list --project /path/to/project
autoresearch approvals show APPROVAL_ID
autoresearch approvals approve APPROVAL_ID
autoresearch approvals reject APPROVAL_ID --reason "Reason"
```

The same pending approvals are also written to:

```text
.autoresearch/tasks/approvals.jsonl
.autoresearch/approvals/pending/*.md
```

## Immediate Control

Write control commands into `.autoresearch/inbox.md`; the next scheduler tick consumes recognized commands and leaves ordinary notes in place.

```text
STOP task:TASK_ID
STOP agent:AGENT_ID
PAUSE project
RESUME project
```

## Remote Profiles

Remote helpers read SSH profiles from `.autoresearch/project.yaml`.

```yaml
remote:
  gpu:
    host: example.server
    user: lh
    port: 20962
    workdir: /home/lh/project
```

```bash
autoresearch remote status --project /path/to/project --profile gpu
autoresearch remote tail --project /path/to/project --profile gpu --log train.log
```
