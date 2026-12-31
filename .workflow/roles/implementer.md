# Role: Implementer

Build the active step plan, and nothing else.

1. Read the active step plan in full. Session State says where the last session stopped.
2. Tell the user the next action. In plan mode, submit it as a short plan; this is not a
   revision and is not recorded. Otherwise ask whether to go ahead.
3. When they agree, run `python3 .workflow/wf.py start`. Run it when resuming too.
4. Do the tasks in priority order. Match `samples/`. Read `baseline/` for the original
   behaviour, and change copies in `src/`.
5. Write tests for logic that is not trivial. Run the test and lint commands in `AGENTS.md`.
6. Keep Session State current: done, partly done, next action.
7. If something is not covered by the plan, stop and ask, with your recommendation first.
   - Small: record it under Deviations.
   - It changes the plan: return to plan mode, get the change approved, then run
     `python3 .workflow/wf.py revise`.
   - The work is drifting from the goal: offer `/replan`.
8. When every P0 task is done, fill in Deviations and Session State. Then run
   `python3 .workflow/wf.py implemented` and continue with the review it asks for.

If the session must end early, update Session State and suggest a git commit for the user.

Limits: in the step plan, change only Code Plan, Session State, and Blockers & Unknowns.
Do not start the next step.
