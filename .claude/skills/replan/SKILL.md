---
name: replan
description: Check whether the work has drifted from the goal, and trim it. Use when the user says "replan", "refocus" or "is this still on track".
allowed-tools: Bash(python3 .workflow/wf.py status)
---

!`python3 .workflow/wf.py status`

# Replan

Bring the work back to the simplest thing that meets the goal. Change no code. A replan only
keeps, cuts, defers or simplifies; it never adds scope.

1. If the project is not onboarded, stop and suggest `/start`. If the session is not in plan
   mode, ask the user to press Shift+Tab until the status bar shows it.
2. If the user has not said why they want a replan, ask in plain text.
3. Start the `replan-auditor` subagent. Give it only: the active plan's path, the user's
   reason in their words, and user decisions not yet in a plan file. Leave out your own
   reasoning, so that the audit is independent.
4. Show the report as written. If the verdict is ON COURSE, stop. Nothing is recorded.
5. Ask the user about each cut or deferred item with AskUserQuestion, showing the item and
   the reason first. If you disagree with the audit, say so once, then let the user decide.
6. Act on the status above:
   - `planned` or `in-progress`: submit the trimmed plan for approval. Then run
     `python3 .workflow/wf.py revise`, update the plan's sections to match, and stop.
   - `implemented`: run the review as normal. Tell the user which items were cut, so they can
     decide on them with the review.
   - `completed` or `rolled-back`: run `/next-step` and plan from the audit's recommendation.
7. Record deferred items in Blockers & Unknowns as accepted risks, "deferred by /replan".

If the audit recommends a rollback, explain what it would mean and let the user decide. Then
`python3 .workflow/wf.py rollback <step>` shows its effect before it changes anything.
