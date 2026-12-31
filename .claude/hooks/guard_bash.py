#!/usr/bin/env python3
"""PreToolUse hook for shell tools: apply the command rules, then take a snapshot."""

from __future__ import annotations

from _adapter import PROJECT, answer, policy, run


def handle(data: dict) -> dict | None:
    """Return the decision for one command."""
    decision = policy.decide_bash(
        PROJECT,
        data["tool_input"]["command"],
        data.get("session_id"),
        data.get("cwd"),
        subagent=bool(data.get("agent_id")),
    )
    if decision.action != "deny" and data.get("tool_use_id"):
        PROJECT.save_run(
            f"snapshot-{data['tool_use_id']}.json", policy.snapshot(PROJECT)
        )
    return answer(decision)


run(handle, blocking=True)
