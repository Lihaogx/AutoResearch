from __future__ import annotations

import platform
import subprocess


def build_approval_notification(project_name: str, summary: str) -> tuple[str, str]:
    return f"AutoResearch: {project_name} approval needed", summary


def notify_macos(title: str, message: str) -> bool:
    if platform.system() != "Darwin":
        return False
    script = (
        f'display notification "{_escape_applescript(message)}" '
        f'with title "{_escape_applescript(title)}"'
    )
    try:
        subprocess.run(
            ["osascript", "-e", script],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        return False
    return True


def _escape_applescript(value: str) -> str:
    return value.replace('"', "'")
