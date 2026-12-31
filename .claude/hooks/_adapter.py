"""Connect Claude Code's hook format to the rules in ``.workflow/``.

Each hook reads one JSON object from stdin, calls the rules and formats the
answer. The rules are in ``.workflow/policy.py``.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".workflow"))

import policy  # noqa: E402
import store  # noqa: E402
import wf  # noqa: E402,F401

PROJECT = store.Project(ROOT)


def run(handler: Callable[[dict], dict | None], blocking: bool = False) -> None:
    """Run a hook. A guard that breaks blocks the action (exit code 2)."""
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            raise ValueError("the hook input is not an object")
        out = handler(data)
    except Exception as e:  # any fault must be reported, not ignored
        print(
            f"Workflow hook error, action {'blocked' if blocking else 'not checked'}: "
            f"{type(e).__name__}: {e}. Tell the user.",
            file=sys.stderr,
        )
        sys.exit(2 if blocking else 1)
    if out:
        message = out.pop("systemMessage", None)
        body: dict = (
            {"hookSpecificOutput": {"hookEventName": data["hook_event_name"], **out}}
            if out
            else {}
        )
        if message:
            body["systemMessage"] = message
        print(json.dumps(body))


def answer(decision: policy.Decision) -> dict | None:
    """Return a permission decision in Claude Code's format."""
    if decision.action == "none":
        return None
    return {
        "permissionDecision": decision.action,
        "permissionDecisionReason": decision.reason,
    }
