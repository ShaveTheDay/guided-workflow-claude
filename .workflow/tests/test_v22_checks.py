"""The 92 checks of version 22, on the new layout.

A check whose expected result changed is marked CHANGED and listed in CHANGES.md.
"""

from helpers import Case

GENERAL = [
    ("git status", 0),
    ("git log --oneline -5", 0),
    ("git branch --list", 0),
    ("git diff plans/x.md", 0),
    ("git commit -m x", 1),
    ("cd src && git -C .. commit -m x", 1),
    ("FOO=1 git --no-pager push origin main", 1),
    ("uv run pytest | tee out.txt; git add .", 1),
    ("echo $(git stash)", 1),
    ("git branch feature", 1),
    ("git branch -d feature", 1),
    ("pip install requests", 1),
    ("rm -rf build", 1),
    ("rm build/x.txt", 0),
    ("date '+%Y-%m-%d %H:%M:%S'", 0),
    ("uv run pytest", 0),
    ("uv add requests", 0),
    ("curl http://x", 1),
]
PROTECTED = [
    ("python3 - <<'EOF'\np='plans/step-001.md'\nopen(p).read()\nEOF", 1),
    ("sed -i 's/a/b/' plans/step-001.md", 1),
    ("echo hi >> plans/step-001.md", 1),
    ("cp plans/step-001.md /tmp/backup.md", 0),
    ("cp src/x.py baseline/x.py", 1),
    ("cat plans/CURRENT_PLAN", 0),
    ("grep -n Status plans/step-001.md", 0),
    ("sed -n '1,20p' plans/step-001.md", 0),
    ("python3 scripts/build.py > out/log.txt 2>&1", 0),
    ("ls -la plans/", 0),
    ('python3 -c "print(1)" | tee plans/x.md', 1),
    ("echo x > .claude/hooks/guard_bash.py", 1),
]


class V22(Case):
    def check_commands(self, cases, sid=None):
        for command, deny in cases:
            with self.subTest(command):
                self.assertEqual(self.bash(command, sid) == "deny", bool(deny))

    def test_shell(self):  # 30 checks
        self.onboard()
        self.build()
        self.check_commands(GENERAL + PROTECTED)

    def test_onboarding(self):  # 9 checks, with the session and the two routes
        text = self.start_session("S0")
        self.assertIn("not onboarded", text)
        self.assertIn("/start", text)
        self.check_commands([
            ("cp -r /src/legacy/. baseline/", 0),
            ("mkdir -p baseline/pkg && cp a.py baseline/pkg/", 0),
            ("sed -i s/a/b/ plans/step-000-initial.md", 1),
        ])
        self.assertNotEqual(self.create("baseline/app.py"), "deny")
        self.assertNotEqual(self.edit("src/main.py"), "deny")
        self.assertNotEqual(self.create("plans/000-goal.md"), "deny")

    def test_files(self):
        self.onboard()
        self.build()
        for path in (
            "baseline/app.py",
            ".claude/hooks/guard_bash.py",
            ".claude/settings.json",
        ):
            self.assertEqual(self.create(path), "deny", path)
        for path in (
            ".claude/skills/next-step/SKILL.md",
            ".claude/agents/reviewer.md",
            "src/main.py",
        ):
            self.assertNotEqual(self.edit(path), "deny", path)
        # CHANGED: a new step plan is created by the script, not with Write.
        self.assertEqual(self.create("plans/step-002-new.md"), "deny")
        self.assertEqual(self.create("plans/step-000-initial.md"), "deny")
        self.assertEqual(self.edit("plans/step-000-initial.md", "Onboard", "x"), "deny")
        # CHANGED: a rollback goes through the script.
        self.assertEqual(
            self.edit(
                "plans/step-000-initial.md",
                "| Status | `completed`",
                "| Status | `rolled-back`",
            ),
            "deny",
        )
        self.assertEqual(
            self.edit(self.active, "Parse the file.\n\n```", "changed"), "deny"
        )
        # CHANGED: a revision is appended by the script.
        self.assertEqual(
            self.edit(
                self.active,
                "# a comment\n```\n",
                "# a comment\n```\n\n### Plan Revision\n",
            ),
            "deny",
        )
        self.assertEqual(
            self.edit(self.active, "- _[nothing yet]_", "- done", replace_all=True),
            "allow",
        )

    def test_plan_text(self):
        # CHANGED: check_plan.py reported bad records after the fact. The script now writes
        # them, so these five checks look at what it writes.
        self.onboard()
        self.approve()
        self.start_session("S1", "clear")
        self.approve("## Objective\n\nFile: `2026-10-20 Holiday.md`\n\n## Tasks\n")
        self.wf("record", "One")
        text = self.read(self.active)
        self.assertEqual(text.count("\n## Objective"), 1)
        self.assertIn("#### Objective\n\nFile: `2026-10-20 Holiday.md`", text)
        self.assertRegex(text, r"\| Created \| \d{4}-\d\d-\d\d \d\d:\d\d:\d\d \|")
        self.assertGreater(
            text.index("## Approved Plan"), text.index("\n## Status Log")
        )
        self.wf("revise", ok=False)  # an empty approval is never recorded

    def test_sessions(self):
        self.onboard()
        self.assertIn("planning session", self.start_session("S1", "clear"))
        self.assertIn("Role: Planner", self.wf("next"))
        self.assertEqual(self.edit("src/main.py"), "deny")
        self.assertNotEqual(self.edit("AGENTS.md"), "deny")
        # CHANGED (3 checks): Claude no longer writes step plans or the active plan's name.
        self.assertEqual(self.create("plans/step-001-x.md"), "deny")
        self.assertEqual(self.edit("plans/state.json"), "deny")
        self.assertEqual(self.create("plans/state.json"), "deny")
        self.check_commands([
            ("echo x > src/main.py", 1),
            ("touch src/new.py", 1),
            ("uv run pytest", 0),
            ("cat src/main.py", 0),
        ])
        self.approve()
        self.wf("record", "One")
        change = ("| Status | `planned`", "| Status | `in-progress`")
        self.assertEqual(self.edit(self.active, *change), "deny")
        self.fill()
        self.assertIn("implementing session", self.start_session("S2", "clear"))
        # CHANGED: the script starts the step; code edits wait until it has.
        self.assertEqual(self.edit(self.active, *change), "deny")
        self.assertEqual(self.edit("src/parser.py"), "deny")
        self.wf("start")
        self.assertEqual(self.edit("src/parser.py"), "allow")
        self.assertEqual(self.edit("src/parser.py", sid="unknown"), "allow")
        self.check_commands([("echo x > src/main.py", 0)])
        self.finish()
        self.approve()
        self.wf("record", "Two")
        self.assertEqual(self.edit("src/main.py"), "deny")
        self.check_commands([("echo x > src/main.py", 1)])
        self.assertEqual(self.edit("plans/state.json"), "deny")  # CHANGED, as above
        self.assertEqual(self.edit(self.active, *change), "deny")

    def test_skill_commands(self):
        # CHANGED: the skills' shell pipelines are replaced by `wf next`.
        for skill in ("start", "next-step"):
            self.assertIn(
                "!`python3 .workflow/wf.py next`",
                self.read(f".claude/skills/{skill}/SKILL.md"),
            )
        self.assertIn("Role: Discoverer", self.wf("next"))
        self.onboard()
        self.assertIn("Role: Planner", self.wf("next"))
