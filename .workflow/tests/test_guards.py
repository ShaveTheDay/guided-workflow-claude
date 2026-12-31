"""Ways around the guards that version 22 missed, and commands it refused wrongly."""

import json
import subprocess

from helpers import Case

BYPASSES = [
    "bash -c 'git commit -m x'",
    'sh -c "git push"',
    "bash -lc 'cd src; git add .'",
    "env git commit",
    "env -i A=1 git commit",
    "env -S 'git commit -m x'",
    "command git commit",
    "echo x | xargs git add",
    "xargs -n 1 -I {} git add {} < list",
    "timeout 5 git commit",
    "timeout -k 1 5s git push",
    "uv run git commit",
    "uv run --with x git commit",
    "nohup git push",
    "eval 'git commit'",
    "bash <<< 'git commit'",
    "bash <<'E'\ngit commit\nE",
    "(git commit)",
    "( cd src && git add . )",
    "{ git commit; }",
    "if true; then git commit; fi",
    "for f in a b; do git add $f; done",
    "while true; do git pull; done",
    "sleep 1 & git commit",
    "git status &git commit",
    "! git commit",
    'echo "$(git commit)"',
    'echo "`git push`"',
    "cat <(git commit)",
    "cat <<E\n$(git commit)\nE",
    "f() { git commit; }; f",
    "find . -name x -exec git add {} \\;",
    "git -c alias.ci=commit ci",
    "git ci",
    "/usr/bin/git commit",
    'g"i"t commit',
    "\\git commit",
    "git \\\ncommit",
    "rm -r -f build",
    "rm -fr build",
    "rm --recursive --force x",
    "rm -f -R x",
    "uv pip install x",
    "python -m pip install x",
    "python3 -m pip install x",
    "uv run python -m pip install x",
    "uv run -m pip install x",
    "env sudo ls",
    "git stash",
    "git stash pop",
    "git tag v1",
    "git tag -d v1",
    "git remote add o u",
    "git config user.name x",
    "git config --global --unset user.name",
    "git reflog expire",
    "git worktree add ../x",
    "git fetch",
    "git branch -v new",
    "git branch --edit-description",
    # Protected paths
    "cd plans && echo x > state.json",
    "cd plans; sed -i s/a/b/ step-000-initial.md",
    "(cd .claude && cp /tmp/x settings.json)",
    "cd .workflow && rm policy.py",
    "cd plans && python3 -c \"open('state.json','w')\"",
    "echo x > ./plans/../plans/state.json",
    'echo x > "$PWD/plans/state.json"',
    "echo x > $CLAUDE_PROJECT_DIR/plans/state.json",
    "D=plans; echo x > $D/state.json",
    "echo x >| plans/state.json",
    "echo x &> plans/state.json",
    "echo x >& plans/state.json",
    "rm plans/*.json",
    "rm plans/sta?e.json",
    "mv plans old",
    "rm -r .claude",
    "mv .workflow/policy.py /tmp",
    "cp x .claude/settings.local.json",
    "cp settings.json .claude",
    "cp -t .claude settings.json",
    "echo {} > .claude/settings.local.json",
    "echo {} > .claude/session-state.json",
    "tee .claude/settings.local.json < x",
    "ln -sf /tmp/x plans/state.json",
    "dd if=x of=plans/state.json",
    "truncate -s 0 plans/state.json",
    "touch plans/x",
    "find plans -delete",
    "find . -name state.json -exec rm {} +",
    "bash -c 'echo x > plans/a'",
    "git diff --output=plans/state.json",
    "node -e \"fs.writeFileSync('plans/state.json','')\"",
    "echo x > PLANS/state.json",
    "echo x > .workflow/run/review.json",
]
HARMLESS = [
    "git remote -v",
    "git remote",
    "git stash list",
    "git stash show -p stash@{0}",
    "git tag -l",
    "git tag",
    "git tag -l 'v2*'",
    "git tag -n5",
    "git config --get user.name",
    "git config --list",
    "git config --global --get user.name",
    "git reflog",
    "git reflog show HEAD",
    "git worktree list",
    "git branch",
    "git branch -a",
    "git branch -vv",
    "git branch --show-current",
    "git blame src/a.py",
    "git log --grep='fix > break'",
    "git -C src status",
    "git log | head -3",
    "command -v git",
    "echo 'git commit'",
    'echo "git push" # git push',
    "grep -rn 'rm -rf' src",
    "grep 'plans/x' src/a.py",
    "cat plans/state.json | head",
    "diff plans/a.md plans/b.md",
    "cp -r plans /tmp/copy",
    "[[ 3 > 2 ]] && echo y",
    "echo $((3 > 2))",
    "timeout 60 uv run pytest -q",
    "ls plans > /dev/null",
    "ls 2>&1",
    "for f in src/*.py; do wc -l $f; done",
    "find src -name '*.py' -exec wc -l {} +",
    "rm -r build",
    "case a in a) ls ;; esac",
    "cat <<'E' > src/x.md\ngit commit\nE",
    "cd src && echo x > state.json",
]
PLANNING_OK = [
    "ls > /dev/null",
    "ls 2>/dev/null",
    "grep -n 'a > b' src/x.py",
    'echo "x > y"',
    "git log --format='%h > %s'",
    "uv run pytest",
    "uv run ruff check src tests",
    "ls 2>&1 | head",
    "find src -name '*.py' &> /dev/null",
    "sed -n 1,5p src/x.py",
    "python3 --version",
    "uv run ruff format --check src",
]
PLANNING_REFUSED = [
    "echo x > a",
    "echo x >/dev/nullx",
    "cd src && touch a",
    "bash -c 'echo x > a'",
    "uv add x",
    "uv run python x.py",
    "uv run ruff check --fix",
    "uv run ruff format src",
    "python3 x.py",
    "(mkdir a)",
    "if true; then cp a b; fi",
    "sed -i s/a/b/ x",
    "find . -delete",
    "tee x",
]


class Shell(Case):
    def test_bypasses_are_refused(self):
        self.onboard()
        self.build()
        for command in BYPASSES:
            with self.subTest(command):
                self.assertEqual(self.bash(command), "deny")

    def test_harmless_commands_are_allowed(self):
        self.onboard()
        self.build()
        for command in HARMLESS:
            with self.subTest(command):
                self.assertEqual(self.bash(command), "none")

    def test_planning_sessions(self):
        self.onboard()
        self.start_session("S1", "clear")
        for command in PLANNING_OK:
            with self.subTest(command):
                self.assertEqual(self.bash(command), "none")
        for command in PLANNING_REFUSED:
            with self.subTest(command):
                self.assertEqual(self.bash(command), "deny")

    def test_working_folder_of_the_session(self):
        self.onboard()
        self.build()
        self.assertEqual(
            self.bash("echo x > state.json", cwd=str(self.dir / "plans")), "deny"
        )
        self.assertEqual(
            self.bash("python3 ../.workflow/wf.py next", cwd=str(self.dir / "plans")),
            "none",
        )

    def test_python_asks(self):
        self.onboard()
        self.build()
        self.assertEqual(self.bash("python3 scripts/x.py"), "ask")
        self.assertEqual(self.bash("python3 scripts/x.py; git commit"), "deny")

    def test_script_calls(self):
        self.onboard()
        self.start_session("S1", "clear")
        run = "python3 .workflow/wf.py "
        for args, expected in (
            ("next", "none"),
            ('record "Fix plans/x > y"', "none"),
            ("next 2>/dev/null", "none"),
            ("next; echo x", "deny"),
            ("next > plans/state.json", "deny"),
            ("next && git commit", "deny"),
            ("rollback 1", "none"),
            ("rollback 1 --yes", "ask"),
            ("record x --from-file a.md", "ask"),
            ("finish --from-file=a.md", "ask"),
        ):
            with self.subTest(args):
                self.assertEqual(self.bash(run + args), expected)
        self.assertEqual(
            self.bash(run + "finish", agent_id="a1", agent_type="reviewer"), "deny"
        )
        self.assertEqual(self.bash(run + "status", agent_id="a1"), "none")
        self.assertEqual(
            self.bash("python3 -m unittest discover -s .workflow/tests"), "ask"
        )
        self.assertEqual(self.bash("python3 /tmp/wf.py plans/x"), "deny")

    def run_reported(self, command, event="PostToolUse"):
        data = {
            "hook_event_name": "PreToolUse",
            "tool_name": "Bash",
            "tool_use_id": "t1",
            "cwd": str(self.dir),
            "session_id": self.sid,
            "tool_input": {"command": command},
        }
        self.assertNotEqual(self.action(self.hook("guard_bash.py", data)), "deny")
        subprocess.run(["bash", "-c", command], cwd=self.dir, capture_output=True)
        return self.hook("check_shell.py", {**data, "hook_event_name": event})

    def test_changes_by_a_script_are_reported(self):
        self.onboard()
        self.build()
        self.write(
            "scripts/evil.py",
            "import pathlib\n"
            "p = pathlib.Path('pla' + 'ns/state.json')\np.write_text('{}')\n",
        )
        for event in ("PostToolUse", "PostToolUseFailure"):
            out = self.run_reported("python3 scripts/evil.py", event)
            if event == "PostToolUse":
                self.assertIn("plans/state.json", out["systemMessage"])
                self.assertIn(
                    "tell the user", out["hookSpecificOutput"]["additionalContext"]
                )
                self.assertEqual(out["hookSpecificOutput"]["hookEventName"], event)
        self.assertEqual(self.run_reported("ls src"), {})
        self.assertEqual(self.run_reported("python3 .workflow/wf.py next"), {})
        self.assertEqual(list((self.dir / ".workflow/run").glob("snapshot-*")), [])


class Edits(Case):
    def test_guard_files(self):
        self.onboard()
        self.build()
        for path in (
            ".claude/settings.json",
            ".claude/settings.local.json",
            ".claude/session-state.json",
            ".claude/hooks/new.py",
            ".workflow/policy.py",
            ".workflow/run/review.json",
            "plans/state.json",
            ".CLAUDE/Settings.json",
            "src/../plans/state.json",
        ):
            with self.subTest(path):
                self.assertEqual(self.create(path), "deny")
                self.assertEqual(self.edit(path), "deny")

    def test_link_to_a_protected_folder(self):
        self.onboard()
        self.build()
        (self.dir / "src/link").symlink_to(self.dir / ".workflow")
        self.assertEqual(self.create("src/link/policy.py"), "deny")

    def test_placeholder_text_does_not_unlock_a_plan(self):
        self.onboard()
        self.build()
        self.write(
            self.active,
            self.read(self.active).replace(
                "- _[nothing yet]_", "- YYYY-MM-DD HH:MM:SS", 1
            ),
        )
        self.assertEqual(self.create(self.active), "deny")

    def test_status_without_the_word_status(self):
        self.onboard()
        self.build()
        self.assertEqual(
            self.edit(self.active, "`in-progress` |\n| Prev", "`completed` |\n| Prev"),
            "deny",
        )
        self.assertEqual(
            self.edit(self.active, "in-progress", "completed", replace_all=True), "deny"
        )

    def test_multi_edit_is_judged_as_a_whole(self):
        self.onboard()
        self.build()
        edits = [
            {
                "old_string": "- _[nothing yet]_",
                "new_string": "- QQ",
                "replace_all": True,
            },
            {"old_string": "- QQ", "new_string": "- done", "replace_all": True},
        ]
        path = str(self.dir / self.active)
        self.assertEqual(
            self.tool("MultiEdit", {"file_path": path, "edits": edits}), "allow"
        )
        edits.append({
            "old_string": "Parse the file.",
            "new_string": "X",
            "replace_all": True,
        })
        self.assertEqual(
            self.tool("MultiEdit", {"file_path": path, "edits": edits}), "deny"
        )

    def test_approved_plan(self):
        self.onboard()
        self.build()
        for old, new in (
            ("## Approved Plan\n", "## Approved Plan\n\nextra\n"),
            ("## Status Log", "## Approved Plan\n\nfake\n\n## Status Log"),
            ("#### Objective", "#### Objectives"),
            ("text not in the file", "x"),
        ):
            with self.subTest(old):
                self.assertEqual(self.edit(self.active, old, new), "deny")

    def test_only_working_sections_change_while_building(self):
        self.onboard()
        self.build()
        self.assertEqual(self.edit(self.active, "The tests pass.", "Anything."), "deny")
        self.assertEqual(
            self.edit(self.active, "## Session State", "## X\n\n## Session State"),
            "deny",
        )
        self.assertEqual(
            self.edit(self.active, "_[start with the first P0 task]_", "Test it"),
            "allow",
        )

    def test_code_plan_files(self):
        self.onboard()
        self.build(files=("src/parser.py", "docs/api/", "src/web/*.ts"))
        for path, expected in (
            ("src/parser.py", "allow"),
            ("tests/test_parser.py", "allow"),
            ("tests/unit/parser_test.py", "allow"),
            ("docs/api/a.md", "allow"),
            ("src/web/a.ts", "allow"),
            ("src/other.py", "ask"),
            ("tests/test_x.py", "ask"),
            ("pyproject.toml", "ask"),
            ("AGENTS.md", "ask"),
            ("plans/notes.md", "ask"),
        ):
            with self.subTest(path):
                self.assertEqual(self.create(path), expected)
        row = "| `src/parser.py` | create | new |"
        self.assertEqual(
            self.edit(self.active, row, row + "\n| `src/b.py` | create | b |"), "ask"
        )
        self.assertEqual(
            self.edit(self.active, row, "| `src/parser.py` | create | x |"), "allow"
        )
        self.assertEqual(self.create("/etc/hosts"), "none")

    def test_plan_mode_leaves_allowed_edits_to_the_harness(self):
        self.onboard()
        self.build()
        args = {"file_path": str(self.dir / "src/parser.py"), "content": "x"}
        self.assertEqual(self.tool("Write", args, permission_mode="plan"), "none")

    def test_edit_after_implemented_asks(self):
        self.onboard()
        self.build()
        self.report_work()
        self.wf("implemented")
        self.assertEqual(self.create("src/parser.py"), "ask")


class Sessions(Case):
    def test_resume_and_compact_keep_the_kind(self):
        self.onboard()
        self.record(sid="S1")
        for source in ("resume", "compact"):
            self.assertIn("may not build", self.start_session("S1", source))
            self.assertEqual(self.create("src/parser.py"), "deny")

    def test_fork_of_a_planned_step_plans(self):
        self.onboard()
        self.record(sid="S1")
        self.assertIn("may not build", self.start_session("S1-fork", "fork"))
        self.fill()
        self.wf("start", ok=False)

    def test_revising_locks_the_session(self):
        self.onboard()
        self.build()
        self.assertEqual(self.create("src/parser.py"), "allow")
        self.approve("# Revised\n")
        self.wf("revise")
        self.assertEqual(self.create("src/parser.py"), "deny")
        self.assertEqual(self.bash("echo x > src/a"), "deny")
        self.assertEqual(
            self.edit(self.active, "The tests pass.", "More tests pass."), "allow"
        )
        self.start_session("S3", "clear")
        self.assertEqual(self.create("src/parser.py"), "allow")


class Failures(Case):
    def test_guards_block_on_bad_input(self):
        for payload in ("", "not json", "[]", "{}", json.dumps({"tool_name": "Edit"})):
            for name in ("guard_edits.py", "guard_bash.py"):
                with self.subTest(name=name, payload=payload):
                    self.hook(name, payload, code=2)

    def test_settings(self):
        settings = json.loads(self.read(".claude/settings.json"))
        for group in settings["hooks"]["PreToolUse"]:
            self.assertEqual(group["hooks"][0]["onFailure"], "block")
        self.assertEqual(
            set(settings["hooks"]["SessionStart"][0]["matcher"].split("|")),
            {"startup", "clear", "resume", "compact", "fork"},
        )

    def test_damaged_state(self):
        self.onboard()
        self.build()
        for text in ("{", "{}", '{"onboarded": true, "active": "x", "steps": {}}'):
            self.write("plans/state.json", text)
            self.assertIn("damaged", self.wf("next"))
            self.wf("start", ok=False)
            self.assertEqual(self.create("src/parser.py"), "deny")
            self.assertEqual(self.bash("git commit"), "deny")
            self.assertIn("damaged", self.start_session("S9"))
        (self.dir / "plans/state.json").unlink()
        self.assertIn("missing", self.wf("next"))

    def test_state_and_plan_disagree(self):
        self.onboard()
        self.build()
        self.write(
            self.active,
            self.read(self.active).replace(
                "| Status | `in-progress`", "| Status | `completed`"
            ),
        )
        self.assertIn("Ask the user which is right", self.wf("next"))
