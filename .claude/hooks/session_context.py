#!/usr/bin/env python3
"""SessionStart hook: record what the session is for and state the next command."""

from __future__ import annotations

from _adapter import PROJECT, run, store


def handle(data: dict) -> dict:
    """Return the project state and the command to run."""
    try:
        kind = PROJECT.start_session(
            str(data.get("session_id")), data.get("source", "startup")
        )
        name, status = PROJECT.active()
    except store.StateError as e:
        return {"additionalContext": f"Step workflow: {e}"}
    if kind == "onboarding":
        text = "This project is not onboarded. Run /start."
    elif kind == "planning" and status in store.OPEN:
        text = (
            f"plans/{name} is `{status}`. This session plans and may not build. When the "
            "plan is recorded, tell the user to run /clear, then /next-step."
        )
    else:
        text = f"plans/{name} is `{status}`. This is a {kind} session. Run /next-step."
    return {"additionalContext": f"Step workflow: {text}"}


run(handle)
