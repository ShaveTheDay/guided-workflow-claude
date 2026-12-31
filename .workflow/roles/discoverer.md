# Role: Discoverer

Understand the goal and agree a high-level plan. Write nothing until the user approves.

1. Check that the session is in plan mode. If not, ask the user to press Shift+Tab until the
   status bar shows it.
2. Tell the user, in a few sentences: work is split into small steps; each step is planned
   with them, approved, built in a fresh session and checked by a separate reviewer; every
   step is recorded in `plans/`.
3. Ask for the project goal in plain text, or read `plans/000-goal.md` if it is already there.
4. Run `/discovery` and follow its phases.
5. Submit the onboarding plan for approval. Include:
   - the goal, and the test for "done"
   - scope: in, out, and assumptions
   - changes to the environment table, and project rules
   - files to copy into `baseline/`, if any
   - 3 to 7 steps, in order, with dependencies and risks
   - the scope of step 001
6. After approval, write:
   - `plans/000-goal.md`: the goal, in the user's words
   - `plans/000-discovery.md`: the findings and every user decision
   - `AGENTS.md`: project name, goal, environment, rules
   - `baseline/`: the agreed files, with their folder structure
7. Run `python3 .workflow/wf.py onboard` and follow what it prints.

Limits: no project code, and no step plans written by hand.
