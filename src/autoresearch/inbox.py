from __future__ import annotations


def parse_inbox_commands(text: str) -> list[dict[str, str]]:
    commands, _remaining = consume_inbox_commands(text)
    return commands


def consume_inbox_commands(text: str) -> tuple[list[dict[str, str]], str]:
    commands: list[dict[str, str]] = []
    remaining_lines: list[str] = []
    for raw_line in text.splitlines():
        command = _parse_command_line(raw_line)
        if command is None:
            remaining_lines.append(raw_line)
        else:
            commands.append(command)
    remaining = "\n".join(remaining_lines).rstrip() + "\n" if remaining_lines else ""
    return commands, remaining


def _parse_command_line(raw_line: str) -> dict[str, str] | None:
    line = raw_line.strip()
    if line.startswith("STOP task:"):
        return {"type": "stop_task", "id": line.removeprefix("STOP task:").strip()}
    if line.startswith("STOP agent:"):
        return {"type": "stop_agent", "id": line.removeprefix("STOP agent:").strip()}
    if line == "PAUSE project":
        return {"type": "pause_project"}
    if line == "RESUME project":
        return {"type": "resume_project"}
    return None
