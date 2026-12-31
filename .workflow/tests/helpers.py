"""Shared fixtures: a temporary copy of the template, driven through its real files."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / ".workflow"))
PLAN = "# Add a parser\n\n## Objective\n\nParse the file.\n\n```sh\n# a comment\n```\n"
REPORT = (
    "## Review — step 001\n\n**Verdict:** {}\n\n### Tests and lint\n- tests: 3 passed\n"
)


class Case(unittest.TestCase):
    """A test with its own copy of the template."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve() / "proj"
        shutil.copytree(
            ROOT,
            self.dir,
            ignore=shutil.ignore_patterns(".git", "run", "__pycache__", ".venv"),
        )
        self.sid = "S0"

    # Files

    def read(self, rel):
        return (self.dir / rel).read_text(encoding="utf-8")

    def write(self, rel, text):
        path = self.dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def state(self):
        return json.loads(self.read("plans/state.json"))

    def status(self):
        s = self.state()
        return s["steps"].get(s["active"])

    @property
    def active(self):
        return "plans/" + self.state()["active"]

    # Hooks and script

    def hook(self, name, payload, *args, code=0):
        r = subprocess.run(
            [sys.executable, str(self.dir / ".claude/hooks" / name), *args],
            input=payload if isinstance(payload, str) else json.dumps(payload),
            capture_output=True,
            text=True,
            cwd=self.dir,
        )
        self.assertEqual(r.returncode, code, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    @staticmethod
    def action(out):
        return out.get("hookSpecificOutput", {}).get("permissionDecision", "none")

    def bash(self, command, sid=None, **extra):
        return self.action(
            self.hook(
                "guard_bash.py",
                {
                    "hook_event_name": "PreToolUse",
                    "tool_name": "Bash",
                    "cwd": str(self.dir),
                    "tool_input": {"command": command},
                    "session_id": sid or self.sid,
                    **extra,
                },
            )
        )

    def tool(self, tool, args, sid=None, **extra):
        return self.action(
            self.hook(
                "guard_edits.py",
                {
                    "hook_event_name": "PreToolUse",
                    "tool_name": tool,
                    "tool_input": args,
                    "session_id": sid or self.sid,
                    **extra,
                },
            )
        )

    def edit(self, path, old="a", new="b", sid=None, **more):
        return self.tool(
            "Edit",
            {
                "file_path": str(self.dir / path),
                "old_string": old,
                "new_string": new,
                **more,
            },
            sid,
        )

    def create(self, path, content="x", sid=None):
        return self.tool(
            "Write", {"file_path": str(self.dir / path), "content": content}, sid
        )

    def start_session(self, sid, source="startup"):
        self.sid = sid
        out = self.hook(
            "session_context.py",
            {"hook_event_name": "SessionStart", "source": source, "session_id": sid},
        )
        return out["hookSpecificOutput"]["additionalContext"]

    def approve(self, plan=PLAN):
        self.hook(
            "capture.py",
            {
                "hook_event_name": "PostToolUse",
                "tool_name": "ExitPlanMode",
                "session_id": self.sid,
                "tool_response": {"plan": plan},
            },
            "plan",
        )

    def review(self, verdict="PASS", **extra):
        self.hook(
            "capture.py",
            {
                "hook_event_name": "SubagentStop",
                "agent_type": "reviewer",
                "agent_id": "a1",
                "session_id": self.sid,
                "last_assistant_message": REPORT.format(verdict),
                **extra,
            },
            "review",
        )

    def wf(self, *args, ok=True):
        env = dict(os.environ, CLAUDE_CODE_SESSION_ID=self.sid)
        r = subprocess.run(
            [sys.executable, ".workflow/wf.py", *args],
            cwd=self.dir,
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(r.returncode, 0 if ok else 1, r.stdout + r.stderr)
        return r.stdout

    # Stages

    def onboard(self):
        self.start_session("S-onboard")
        self.write("plans/000-goal.md", "# Project Goal\n\n## Goal\n\nParse files.\n")
        self.write(
            "plans/000-discovery.md",
            "# Discovery Notes\n\n## 1. Goal Interpretation\n\nA parser.\n",
        )
        self.write(
            "AGENTS.md",
            self.read("AGENTS.md").replace("_[set during discovery]_", "Parser"),
        )
        self.approve("# Onboarding\n\n1. Parser\n")
        self.wf("onboard")

    def record(self, title="Add a parser", sid="S-plan"):
        self.start_session(sid, "clear")
        self.approve()
        self.wf("record", title)

    def fill(self, files=("src/parser.py",)):
        text = self.read(self.active)
        rows = "".join(f"| `{f}` | create | new |\n" for f in files)
        for old, new in (
            (
                "_[One paragraph. A reader can tell from it whether the step succeeded.]_",
                "Parse the file.",
            ),
            (
                "| _[path from the project root]_ | _[create or modify]_ | _[summary]_ |\n",
                rows,
            ),
            ("_[a result that can be tested]_", "The tests pass."),
        ):
            assert old in text
            text = text.replace(old, new)
        self.write(self.active, text)

    def build(self, sid="S-build", files=("src/parser.py",)):
        """Go from onboarded to an in-progress step."""
        self.record()
        self.fill(files)
        self.start_session(sid, "clear")
        self.wf("start")

    def report_work(self):
        text = self.read(self.active)
        text = text.replace(
            '_[Filled in at the end of the step. "None" if there were none.]_', "None"
        )
        text = text.replace("- _[nothing yet]_", "- parser", 1)
        self.write(self.active, text)

    def finish(self):
        self.report_work()
        self.wf("implemented")
        self.review()
        self.wf("finish")
