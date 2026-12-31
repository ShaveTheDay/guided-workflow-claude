#!/usr/bin/env python3
"""Save approved plans and review reports as the harness saw them.

Nothing is recorded here. The workflow script uses the saved text when Claude
runs ``record``, ``revise``, ``onboard`` or ``finish``.
"""

from __future__ import annotations

import sys

from _adapter import PROJECT, run, store, wf


def save_plan(data: dict) -> dict | None:
    """Save the plan the user approved in plan mode."""
    plan = (data.get("tool_response") or {}).get("plan")
    if data.get("agent_id") or not plan:
        return None
    PROJECT.save_run(
        "pending-plan.json",
        {"plan": plan, "session": data.get("session_id"), "captured": store.now()},
    )
    return None


def save_review(data: dict) -> dict | None:
    """Save the reviewer subagent's final report and its verdict."""
    report = (data.get("tool_input") or {}).get("message") or data.get(
        "last_assistant_message"
    )
    if data.get("agent_type") != "reviewer" or not report:
        return None
    name, status = PROJECT.active()
    if status != "implemented":
        return None
    review = wf.make_review(
        PROJECT, name, report, store.CAPTURED.replace("the approval", "the reviewer")
    )
    review["agent"] = data.get("agent_id")
    old = PROJECT.load_run("review.json")
    # In auto mode the report arrives first and a closing remark follows it.
    if review["verdict"] == "UNREADABLE" and old.get("agent") == review["agent"]:
        return None
    PROJECT.save_run("review.json", review)
    return None


run(save_plan if sys.argv[1] == "plan" else save_review)
