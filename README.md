# AutoResearch

Local control plane for long-running research agents.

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
