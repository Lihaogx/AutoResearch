from autoresearch.notify import build_approval_notification


def test_build_approval_notification():
    title, message = build_approval_notification("PH_IDEA", "Start remote training")

    assert title == "AutoResearch: PH_IDEA approval needed"
    assert "Start remote training" in message
