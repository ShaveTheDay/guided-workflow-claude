#!/usr/bin/env python3
"""PostToolUse and PostToolUseFailure hook for shell tools: report protected files that changed."""

from __future__ import annotations

from _adapter import PROJECT, policy, run, wf


def handle(data: dict) -> dict | None:
    """Compare protected files with the snapshot taken before the command."""
    name = f"snapshot-{data.get('tool_use_id')}.json"
    if not (PROJECT.run / name).is_file():
        return None
    before = PROJECT.load_run(name)
    PROJECT.clear_run(name)
    changed = policy.changed_files(before, policy.snapshot(PROJECT))
    if f"{wf.WF} " in data["tool_input"]["command"]:
        changed = [f for f in changed if not f.startswith("plans/")]
    if not changed:
        return None
    text = f"Protected files changed while a shell command ran: {', '.join(changed)}."
    return {
        "systemMessage": f"{text} Check them with git diff.",
        "additionalContext": f"{text} Stop and tell the user. Do not repair them yourself.",
    }


run(handle)
