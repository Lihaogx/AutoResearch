from autoresearch.inbox import parse_inbox_commands


def test_parse_stop_and_pause_commands():
    text = """
    Please check this.

    STOP task:task_1
    STOP agent:code_agent
    PAUSE project
    RESUME project
    """

    commands = parse_inbox_commands(text)

    assert commands == [
        {"type": "stop_task", "id": "task_1"},
        {"type": "stop_agent", "id": "code_agent"},
        {"type": "pause_project"},
        {"type": "resume_project"},
    ]
