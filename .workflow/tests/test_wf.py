"""The workflow script: a whole step, and every change it must refuse."""

import subprocess

from helpers import PLAN, REPORT, Case


class Flow(Case):
    def test_two_steps_without_manual_bookkeeping(self):
        self.assertIn("Role: Discoverer", self.wf("next"))
        self.onboard()
        self.assertEqual(self.status(), "completed")
        self.assertIn("### Approved — ", self.read("plans/step-000-initial.md"))
        self.assertNotIn("{{", self.read("plans/step-000-initial.md"))
        self.build()
        self.assertEqual(self.active, "plans/step-001-add-a-parser.md")
        text = self.read(self.active)
        self.assertNotIn("{{", text)
        self.assertIn("### Add a parser", text)
        self.assertIn("#### Objective", text)
        self.assertIn("\n# a comment\n", text)  # code is left alone
        self.assertIn("captured from the approval", text)
        self.finish()
        text = self.read(self.active)
        self.assertEqual(self.status(), "completed")
        self.assertIn("### Review — ", text)
        self.assertIn("captured from the reviewer", text)
        self.assertLess(text.index("## Reviews"), text.index("## Approved Plan"))
        for change in (
            "`planned` → `in-progress`",
            "`in-progress` → `implemented`",
            "`implemented` → `completed`",
        ):
            self.assertIn(change, text)
        self.assertEqual(text.count("| When | Change | Note |"), 1)
        self.record("Second step")
        self.assertEqual(self.active, "plans/step-002-second-step.md")
        self.assertIn(
            "| Previous plan | step-001-add-a-parser.md |", self.read(self.active)
        )

    def test_roles(self):
        self.onboard()
        self.start_session("S1", "clear")
        self.assertIn("# Role: Planner", self.wf("next"))
        self.approve()
        self.wf("record", "One")
        self.assertNotIn("# Role", self.wf("next"))  # planned here, so not built here
        self.fill()
        self.start_session("S2", "clear")
        self.assertIn("# Role: Implementer", self.wf("next"))
        self.wf("start")
        self.report_work()
        self.wf("implemented")
        self.assertIn("# Role: Reviewer", self.wf("next"))

    def test_resuming_discards_the_resume_plan(self):
        self.onboard()
        self.build()
        self.start_session("S3", "clear")
        self.approve("# Resume: do task 2\n")
        self.wf("start")
        self.assertIn("no newly approved plan", self.wf("revise", ok=False))
        self.assertNotIn("Resume", self.read(self.active))

    def test_failed_review_then_pass(self):
        self.onboard()
        self.build()
        self.report_work()
        self.wf("implemented")
        self.review("FAIL")
        self.assertIn("FAIL", self.wf("finish", ok=False))
        self.wf("reopen")
        self.assertEqual(self.status(), "in-progress")
        self.wf("implemented")
        self.assertIn("no review", self.wf("finish", ok=False))
        self.review("PASS")
        self.wf("finish")
        self.assertEqual(self.read(self.active).count("\n### Review — "), 2)

    def test_code_change_makes_a_review_stale(self):
        for git in (False, True):
            with self.subTest(git=git):
                self.setUp()
                if git:
                    subprocess.run(["git", "init", "-q"], cwd=self.dir, check=True)
                self.onboard()
                self.build()
                self.report_work()
                self.wf("implemented")
                self.review()
                self.write("src/pkg/docs/parser.py", "changed\n")
                self.assertIn("code changed", self.wf("finish", ok=False))
                self.review()
                self.write("docs/output/report.md", "not code\n")
                self.assertIn("review passed", self.wf("reopen", ok=False))
                self.wf("finish")

    def test_rollback(self):
        self.onboard()
        self.build()
        self.finish()
        self.record("Two")
        out = self.wf("rollback", "0", ok=False)
        self.assertIn("step-001-add-a-parser.md, step-002-two.md", out)
        self.assertEqual(self.active, "plans/step-002-two.md")
        self.wf("rollback", "0", "--yes")
        self.assertEqual(self.active, "plans/step-000-initial.md")
        for name in ("step-001-add-a-parser.md", "step-002-two.md"):
            self.assertEqual(self.state()["steps"][name], "rolled-back")
            self.assertIn("| Status | `rolled-back` |", self.read(f"plans/{name}"))
        self.record("Three")
        self.assertEqual(self.active, "plans/step-003-three.md")

    def test_text_copied_by_the_model_is_marked(self):
        self.onboard()
        self.start_session("S1", "clear")
        self.write("docs/plan.md", PLAN)
        self.wf("record", "One", "--from-file", "docs/plan.md")
        self.assertIn("copied by the model", self.read(self.active))
        self.fill()
        self.start_session("S2", "clear")
        self.wf("start")
        self.report_work()
        self.wf("implemented")
        self.write("docs/review.md", REPORT.format("PASS"))
        self.wf("finish", "--from-file", "docs/review.md")
        self.assertEqual(self.read(self.active).count("copied by the model"), 2)


class Refusals(Case):
    COMMANDS = {
        "onboard": [],
        "record": ["T"],
        "revise": [],
        "start": [],
        "implemented": [],
        "finish": [],
        "reopen": [],
        "migrate": [],
    }
    ALLOWED = {
        "new": {"onboard"},
        "completed": {"record"},
        "planned": {"revise", "start"},
        "in-progress": {"revise", "start", "implemented"},
        "implemented": {"finish", "reopen"},
    }

    def stage(self, status):
        self.setUp()
        if status == "new":
            self.write("plans/000-goal.md", "## Goal\n\nParse.\n")
            self.write("plans/000-discovery.md", "## 1. Goal\n\nParse.\n")
            self.write("AGENTS.md", "x")
            return
        self.onboard()
        if status == "planned":
            self.record()
            self.fill()
            self.start_session("S-build", "clear")
        elif status != "completed":
            self.build()
            self.report_work()
        if status == "implemented":
            self.wf("implemented")

    def test_every_command_in_every_status(self):
        for status, allowed in self.ALLOWED.items():
            for command, args in self.COMMANDS.items():
                with self.subTest(status=status, command=command):
                    self.stage(status)
                    self.approve()
                    if command == "finish":
                        self.review()
                    before = self.read("plans/state.json")
                    out = self.wf(command, *args, ok=command in allowed)
                    if command not in allowed:
                        self.assertIn("Refused: ", out)
                        self.assertRegex(out, "\nNext: |Run|restore")
                        self.assertEqual(self.read("plans/state.json"), before)

    def test_approval_is_needed_and_used_once(self):
        self.stage("new")
        self.assertIn("no newly approved plan", self.wf("onboard", ok=False))
        self.onboard()
        self.start_session("S1", "clear")
        self.wf("record", "One", ok=False)
        self.approve()
        self.wf("record", "One")
        self.wf("revise", ok=False)

    def test_startup_clears_an_old_approval(self):
        self.onboard()
        self.approve()
        self.start_session("S1", "startup")
        self.wf("record", "One", ok=False)

    def test_onboarding_needs_its_files(self):
        self.approve()
        self.assertIn("000-goal.md", self.wf("onboard", ok=False))
        self.write("plans/000-goal.md", "## Goal\n\nParse.\n")
        self.assertIn("000-discovery.md", self.wf("onboard", ok=False))
        self.write("plans/000-discovery.md", "## 1. Goal\n\nParse.\n")
        self.assertIn("AGENTS.md", self.wf("onboard", ok=False))

    def test_empty_sections(self):
        self.onboard()
        self.record()
        self.start_session("S2", "clear")
        self.assertIn("Objective", self.wf("start", ok=False))
        self.fill()
        self.wf("start")
        self.assertIn("Deviations", self.wf("implemented", ok=False))

    def test_planning_session_cannot_start(self):
        self.onboard()
        self.record()
        self.fill()
        self.assertIn("/clear", self.wf("start", ok=False))

    def test_reviews_that_do_not_count(self):
        self.stage("implemented")
        self.review(agent_type="Explore")
        self.assertIn("no review", self.wf("finish", ok=False))
        self.review("PASS | FAIL")
        self.assertIn("UNREADABLE", self.wf("finish", ok=False))
        self.review("PASS")
        self.hook(
            "capture.py",
            {  # a closing remark after the report
                "hook_event_name": "SubagentStop",
                "agent_type": "reviewer",
                "agent_id": "a1",
                "last_assistant_message": "Done.",
            },
            "review",
        )
        self.wf("finish")

    def test_rollback_target(self):
        self.onboard()
        self.record()
        for target in ("7", "1", "x"):
            self.assertIn(
                "not a completed step", self.wf("rollback", target, "--yes", ok=False)
            )


class Migrate(Case):
    PLAN = (
        "# Step Plan\n\n## Meta\n\n| Field          | Value |\n|---|---|\n"
        "| Status         | `{}` |\n| Last updated   | 2026-01-01 10:00:00 |\n\n"
        "## Objective\n\nDo it.\n\n## Code Plan\n\n### Files to Create / Modify\n\n"
        "| File | Action |\n|---|---|\n| `src/a.py` | `create` |\n\n"
        "### Deviations from Approved Plan\n\nNone\n\n"
        "## Verification Criteria\n\n- [ ] Works\n\n"
        "## Session State (Handoff Context)\n\n**Completed in this session:**\n- a\n\n---\n\n"
        "## Approved Plan\n\n### Approved — 2026-01-01 10:00:00\n\nThe plan.\n"
    )

    def v22(self, onboarded="true"):
        (self.dir / "plans/state.json").unlink()
        self.write("plans/CURRENT_PLAN", "step-001-a.md\n")
        self.write(
            ".claude/CLAUDE.md", f"- **Onboarded:** `{onboarded}`  <!-- true -->\n"
        )
        self.write("plans/step-000-initial.md", self.PLAN.format("completed"))
        self.write("plans/step-001-a.md", self.PLAN.format("in-progress"))

    def test_completed_and_in_progress_steps(self):
        self.v22()
        self.assertIn("migrate", self.wf("next"))
        self.assertEqual(self.bash("python3 .workflow/wf.py migrate"), "none")
        before = self.read("plans/step-000-initial.md")
        self.wf("migrate")
        self.assertEqual(self.read("plans/step-000-initial.md"), before)
        self.assertEqual(
            self.state()["steps"],
            {"step-000-initial.md": "completed", "step-001-a.md": "in-progress"},
        )
        self.start_session("S1")
        self.wf("start")
        self.assertEqual(self.create("src/a.py"), "allow")
        self.assertEqual(self.edit(self.active, "- a\n", "- b\n"), "allow")
        self.assertEqual(self.edit(self.active, "The plan.", "x"), "deny")
        self.wf("implemented")
        self.review()
        self.wf("finish")
        text = self.read(self.active)
        self.assertIn("`completed`", text)
        self.assertNotIn("2026-01-01 10:00:00 |", text)
        self.assertIn("## Status Log", text)
        self.assertTrue(text.rstrip().endswith("The plan."))
        self.wf("migrate", ok=False)

    def test_not_onboarded(self):
        self.v22("false")
        self.wf("migrate")
        self.assertIn("Discoverer", self.wf("next"))

    def test_unreadable_status(self):
        self.v22()
        self.write("plans/step-000-initial.md", "| Status | done |\n")
        self.assertIn("no valid status", self.wf("migrate", ok=False))
