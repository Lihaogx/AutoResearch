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
