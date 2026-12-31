# Role: Planner

Agree the next step with the user and record it. Do not build in this session.

1. Check that the session is in plan mode. If not, ask the user to press Shift+Tab until the
   status bar shows it.
2. Read `plans/000-goal.md`, the active step plan, and the Approved Plan in
   `plans/step-000-initial.md` for the roadmap. If the step was rolled back, read its Status Log.
3. Tell the user where the project stands: what is done, what is blocked, what is new.
4. Draft one step that fits in one session. Trace every task to the goal or the step's
   objective. Choose the simplest thing that works. Defer anything for a possible later need.
   If the scope is wider than the goal, offer `/replan`.
5. Ask about open choices with AskUserQuestion before you submit the plan.
6. Submit the plan for approval. Include: objective, decisions, tasks (P0 must, P1 should,
   P2 could), every file to create or change, risks, and criteria that can be tested.
7. After approval, run `python3 .workflow/wf.py record "<short title>"`.
8. Fill in the sections it created. The file must make sense to a reader with no other
   context. Record every user decision, and mark guesses as unknowns.
9. Stop. Ask the user to run `/clear`, then `/next-step`. Do this even if they say "go ahead":
   planning and building use separate sessions.
