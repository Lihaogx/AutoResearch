# Agent Runner Core Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build the first real AutoResearch execution loop: agents can be registered from the CLI, the scheduler can invoke a safe runner for assigned tasks, task results are persisted, and project mirror files plus working memory are updated.

**Architecture:** Add a small runner abstraction that returns structured results without introducing long-running process supervision yet. Keep SQLite authoritative for state, and use the existing project mirror for human-readable outputs. The scheduler should remain simple: process inbox commands, assign new tasks, run one supported task per tick, evaluate monitors, then sync mirrors.

**Tech Stack:** Python 3.12, `argparse`, `sqlite3`, `dataclasses`, `pathlib`, `json`, `subprocess`, `pytest`.

---

## Task 1: Event Logging API

**Files:**

- Modify: `src/autoresearch/db.py`
- Test: `tests/test_db.py`

**Step 1: Write failing tests**

Add tests that call `store.record_event(project_id, task_id, agent_id, event_type, payload)` and then assert `store.list_events(project_id)` returns events ordered by creation id with JSON payloads decoded into dicts.

**Step 2: Run the focused test**

Run:

```bash
.venv/bin/python -m pytest tests/test_db.py::test_store_records_and_lists_events -v
```

Expected: FAIL because event APIs do not exist.

**Step 3: Implement minimal APIs**

Add:

- `Store.record_event(...) -> None`
- `Store.list_events(project_id: str | None = None, limit: int | None = None) -> list[dict]`

The returned event dict should include `id`, `project_id`, `task_id`, `agent_id`, `type`, `payload`, and `created_at`.

**Step 4: Verify**

Run:

```bash
.venv/bin/python -m pytest tests/test_db.py::test_store_records_and_lists_events -v
```

Expected: PASS.

## Task 2: Agent Registration CLI

**Files:**

- Modify: `src/autoresearch/cli.py`
- Test: `tests/test_cli_smoke.py`

**Step 1: Write failing tests**

Add a CLI smoke test:

```python
assert main([
    "--db", str(db_path),
    "agent", "register",
    "idea_agent",
    "--runner", "echo",
    "--capability", "idea",
    "--capability", "summary",
    "--project", str(project_dir),
]) == 0
```

Then assert `agent list` prints `idea_agent\tidle\techo`.

**Step 2: Run the focused test**

Expected: FAIL because `agent register` does not exist.

**Step 3: Implement minimal CLI**

Import `register_agent` from `autoresearch.agents`.

Add:

- `autoresearch agent register AGENT_ID --runner RUNNER --capability CAP --project PATH`
- `--capability` should be repeatable and required at least once.
- `--project` should be optional; if present, resolve it to project id through `_require_project`.

**Step 4: Verify**

Run focused CLI test and existing agent CLI tests.

## Task 3: Runner Abstraction And Echo Runner

**Files:**

- Create: `src/autoresearch/runners.py`
- Test: `tests/test_runners.py`

**Step 1: Write failing tests**

Test:

- `run_task_with_agent(project, task, agent)` returns a `RunnerResult`.
- For `runner="echo"`, status is `succeeded`.
- Output includes task id, title, type, and agent id.
- Unsupported runner returns status `blocked` or raises a clear `ValueError`; choose one behavior and test it.

**Step 2: Run focused tests**

Expected: FAIL because `runners.py` does not exist.

**Step 3: Implement minimal code**

Create:

```python
@dataclass(frozen=True)
class RunnerResult:
    status: str
    summary: str
    output: str
```

Add:

```python
def run_task_with_agent(project: Project, task: Task, agent: Agent) -> RunnerResult:
    ...
```

For `echo`, return `succeeded` with deterministic output.

For `codex`, `claude`, and `api`, return `blocked` with a summary saying the adapter is not configured yet.

**Step 4: Verify**

Run:

```bash
.venv/bin/python -m pytest tests/test_runners.py -v
```

## Task 4: Agent Mirror Writers

**Files:**

- Modify: `src/autoresearch/mirror.py`
- Test: `tests/test_mirror.py`

**Step 1: Write failing tests**

Test writing:

- `.autoresearch/agents/<agent_id>/state.md`
- `.autoresearch/agents/<agent_id>/outbox.md`
- `.autoresearch/agents/<agent_id>/log.jsonl`

The outbox should contain task id, status, summary, and output excerpt. The log should append JSONL events rather than overwrite prior entries.

**Step 2: Implement writer**

Add:

- `write_agent_state(project, agent, task=None)`
- `append_agent_outbox(project, agent, task, result)`
- `append_agent_log(project, agent, event_type, payload)`

**Step 3: Verify**

Run focused mirror tests.

## Task 5: Working Memory Append

**Files:**

- Create: `src/autoresearch/memory.py`
- Test: `tests/test_memory.py`

**Step 1: Write failing tests**

Test that `append_working_summary(project, task, agent, result)` appends a dated bullet to `.autoresearch/memory/working_summary.md` with task id, agent id, status, and summary.

**Step 2: Implement minimal helper**

Keep it append-only and deterministic enough for tests by accepting an optional `now` string.

**Step 3: Verify**

Run focused memory tests.

## Task 6: Scheduler Executes Supported Running Tasks

**Files:**

- Modify: `src/autoresearch/scheduler.py`
- Modify: `src/autoresearch/db.py`
- Test: `tests/test_scheduler.py`

**Step 1: Write failing tests**

Create project, task type `summary`, and agent `echo` with capability `summary`. Call `scheduler_tick(store)`. Assert:

- Task becomes `succeeded`.
- Agent becomes `idle`.
- Agent outbox contains result.
- Working summary contains task id.
- Events include assignment and runner success.

Also test unsupported `codex` runner:

- Task becomes `blocked`.
- Agent returns to `idle`.
- Outbox explains adapter not configured.

**Step 2: Implement minimal scheduler flow**

After assigning new tasks, run tasks whose agents are `running` and whose runner is supported by `run_task_with_agent`.

Needed store helpers:

- list running tasks for project.
- find running agent for project/capability, or track assignment relation minimally through current capability matching.

Conservative first version: after assignment in a tick, return the claimed assignment and execute that pair immediately. This avoids adding a task-agent assignment table.

**Step 3: Verify**

Run:

```bash
.venv/bin/python -m pytest tests/test_scheduler.py -v
```

## Task 7: README And Full Verification

**Files:**

- Modify: `README.md`

**Step 1: Document**

Add:

- `agent register` example.
- `echo` runner dry-run explanation.
- scheduler execution loop behavior.

**Step 2: Verify all**

Run:

```bash
.venv/bin/python -m pytest -q
scripts/smoke.sh
git diff --check
```

Expected: all pass.
