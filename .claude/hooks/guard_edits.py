#!/usr/bin/env python3
"""PreToolUse hook for the edit tools: apply the file and plan rules."""

from __future__ import annotations

from _adapter import PROJECT, answer, policy, run


def handle(data: dict) -> dict | None:
    """Return the decision for one edit."""
    return answer(
        policy.decide_edit(
            PROJECT,
            data["tool_name"],
            data["tool_input"],
            data.get("session_id"),
            plan_mode=data.get("permission_mode") == "plan",
        )
    )


run(handle, blocking=True)
